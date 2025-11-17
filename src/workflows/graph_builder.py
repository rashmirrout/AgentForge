"""
LangGraph workflow builder for agentic conversations.

Implements a 7-node state machine for iterative agentic workflows:
1. Context Preparation
2. Inference (LLM Call)
3. Tool Execution
4. Aggregation
5. Evaluation
6. Decision (Continue/Stop)
7. Final Response
"""

import logging
from typing import Dict, Any, List, Optional
import uuid
from datetime import datetime

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from .workflow_state import WorkflowState
from .context_manager import ContextManager
from ..core.llm_manager import LLMManager
from ..mcp.client import MCPClient
from ..database.db_manager import DatabaseManager
from ..database.models import Message, MessageRole, ToolExecution, ToolExecutionStatus

logger = logging.getLogger(__name__)

class GraphBuilder:
    """
    Builds and executes LangGraph-based agentic workflows.
    
    The workflow consists of 7 nodes that process conversation state:
    - prepare_context: Prepare conversation context with memory management
    - call_llm: Generate LLM response with potential tool calls
    - execute_tools: Execute any requested tool calls
    - aggregate_results: Combine tool results with conversation
    - evaluate_state: Check loop conditions and token budget
    - decide_next: Decide whether to continue or finish
    - finalize_response: Prepare final response for user
    """
    
    def __init__(
        self,
        llm_manager: LLMManager,
        mcp_client: MCPClient,
        db_manager: DatabaseManager,
        context_manager: ContextManager,
        permission_callback=None
    ):
        """
        Initialize graph builder.
        
        Args:
            llm_manager: LLM manager for generating responses
            mcp_client: MCP client for tool execution
            db_manager: Database manager for persistence
            context_manager: Context manager for memory
            permission_callback: Optional callback for requesting tool execution permission
                                Signature: async (tool_name, arguments) -> tuple[bool, bool]
        """
        self.llm_manager = llm_manager
        self.mcp_client = mcp_client
        self.db_manager = db_manager
        self.context_manager = context_manager
        self.permission_callback = permission_callback
        self.always_approve_tools = False  # Session-wide auto-approve flag
        
        # Build the graph
        self.graph = self._build_graph()
        
        logger.info("LangGraph workflow builder initialized")
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state machine."""
        # Create graph
        workflow = StateGraph(WorkflowState)
        
        # Add nodes
        workflow.add_node("prepare_context", self._prepare_context_node)
        workflow.add_node("call_llm", self._call_llm_node)
        workflow.add_node("execute_tools", self._execute_tools_node)
        workflow.add_node("aggregate_results", self._aggregate_results_node)
        workflow.add_node("evaluate_state", self._evaluate_state_node)
        workflow.add_node("decide_next", self._decide_next_node)
        workflow.add_node("finalize_response", self._finalize_response_node)
        
        # Define edges
        workflow.set_entry_point("prepare_context")
        
        workflow.add_edge("prepare_context", "call_llm")
        workflow.add_edge("call_llm", "execute_tools")
        workflow.add_edge("execute_tools", "aggregate_results")
        workflow.add_edge("aggregate_results", "evaluate_state")
        workflow.add_edge("evaluate_state", "decide_next")
        
        # Conditional edge from decide_next
        workflow.add_conditional_edges(
            "decide_next",
            self._should_continue,
            {
                "continue": "prepare_context",  # Loop back
                "finish": "finalize_response"
            }
        )
        
        workflow.add_edge("finalize_response", END)
        
        # Compile with checkpointer
        checkpointer = MemorySaver()
        compiled = workflow.compile(checkpointer=checkpointer)
        
        logger.info("LangGraph workflow compiled with 7 nodes")
        return compiled
    
    async def _prepare_context_node(self, state: WorkflowState) -> WorkflowState:
        """
        Node 1: Prepare conversation context.
        
        Manages short-term and long-term memory, optimizes for caching.
        """
        logger.debug(f"[Node 1] Preparing context for thread {state.thread_id}")
        
        try:
            # Prepare context with memory management
            short_term, summary, tokens = self.context_manager.prepare_context(
                state.messages,
                state.long_term_summary,
                state.token_budget
            )
            
            state.short_term_context = short_term
            state.long_term_summary = summary
            state.total_tokens_used = tokens
            
            # Check if caching should be used
            if self.llm_manager.current_provider:
                state.use_cache = (
                    self.llm_manager.current_provider.supports_caching and
                    len(state.short_term_context) > 10
                )
            
            logger.info(
                f"Context prepared: {len(short_term)} messages, "
                f"{tokens} tokens, cache={state.use_cache}"
            )
            
        except Exception as e:
            logger.error(f"Error in prepare_context: {e}")
            state.set_error(str(e))
        
        return state
    
    async def _call_llm_node(self, state: WorkflowState) -> WorkflowState:
        """
        Node 2: Call LLM for inference.
        
        Generates response and detects tool call requests.
        """
        logger.debug(f"[Node 2] Calling LLM (iteration {state.iteration_count})")
        
        try:
            # Get messages in LLM format
            messages = state.get_messages_for_llm()
            
            # Add available tools to system message
            tools_info = self._get_tools_info()
            if tools_info:
                system_msg = {
                    "role": "system",
                    "content": f"You have access to the following tools:\n{tools_info}\n\nTo use a tool, respond with: TOOL_CALL: <tool_name> <json_arguments>"
                }
                messages.insert(0, system_msg)
            
            # Generate response
            response_text = ""
            async for chunk in self.llm_manager.generate_response(
                messages,
                stream=True,
                use_cache=state.should_use_cache()
            ):
                response_text += chunk
            
            state.current_response = response_text
            
            # Parse for tool calls
            self._parse_tool_calls(state, response_text)
            
            # Count tokens
            token_count = self.llm_manager.count_tokens(response_text)
            state.total_tokens_used += token_count
            
            logger.info(
                f"LLM response generated: {len(response_text)} chars, "
                f"{len(state.pending_tool_calls)} tool calls"
            )
            
        except Exception as e:
            logger.error(f"Error in call_llm: {e}")
            state.set_error(str(e))
        
        return state
    
    async def _execute_tools_node(self, state: WorkflowState) -> WorkflowState:
        """
        Node 3: Execute tool calls.
        
        Executes any tools requested by the LLM.
        """
        logger.debug(f"[Node 3] Executing {len(state.pending_tool_calls)} tools")
        
        if not state.pending_tool_calls:
            logger.debug("No tools to execute")
            return state
        
        try:
            for tool_call in state.pending_tool_calls:
                tool_name = tool_call["tool_name"]
                arguments = tool_call["arguments"]
                
                # Parse server and tool name (format: server_name.tool_name)
                if "." in tool_name:
                    server_name, actual_tool = tool_name.split(".", 1)
                    full_tool_name = tool_name
                else:
                    # Try to find the tool in built-in servers first
                    server_name = "filesystem"  # Default to filesystem server
                    actual_tool = tool_name
                    full_tool_name = f"{server_name}.{actual_tool}"
                    
                    # Check if tool exists in filesystem server
                    all_tools = self.mcp_client.get_all_tools()
                    if server_name in all_tools:
                        tool_found = any(t.get('name') == actual_tool for t in all_tools[server_name])
                        if not tool_found:
                            logger.warning(f"Tool {tool_name} not found in filesystem server")
                            state.add_tool_result(tool_name, {"error": f"Tool not found: {tool_name}"}, False)
                            continue
                    else:
                        logger.warning(f"Filesystem server not available")
                        state.add_tool_result(tool_name, {"error": "Filesystem server not available"}, False)
                        continue
                
                # Request permission before execution (if callback provided and not auto-approved)
                if self.permission_callback and not self.always_approve_tools:
                    logger.info(f"🔐 Requesting permission for: {full_tool_name}")
                    approved, always_approve = await self.permission_callback(full_tool_name, arguments)
                    
                    if always_approve:
                        self.always_approve_tools = True
                        logger.info("✅ Auto-approve enabled for this session")
                    
                    if not approved:
                        logger.warning(f"❌ Tool execution denied by user: {full_tool_name}")
                        state.add_tool_result(
                            actual_tool, 
                            {"error": "Tool execution denied by user"}, 
                            False
                        )
                        continue
                
                # Execute tool
                logger.info(f"🔧 Executing tool: {server_name}.{actual_tool} with args: {arguments}")
                result = await self.mcp_client.call_tool(server_name, actual_tool, arguments)
                
                # Store result
                success = result and "error" not in result
                state.add_tool_result(actual_tool, result, success)
                
                if success:
                    logger.info(f"✅ Tool {actual_tool} executed successfully")
                else:
                    logger.error(f"❌ Tool {actual_tool} failed: {result.get('error') if isinstance(result, dict) else result}")
                
                # Save to database
                await self._save_tool_execution(state, actual_tool, arguments, result)
            
            logger.info(f"Executed {len(state.pending_tool_calls)} tools")
            
        except Exception as e:
            logger.error(f"Error in execute_tools: {e}", exc_info=True)
            state.set_error(str(e))
        
        finally:
            state.clear_pending_tools()
        
        return state
    
    async def _aggregate_results_node(self, state: WorkflowState) -> WorkflowState:
        """
        Node 4: Aggregate tool results.
        
        Combines tool results back into conversation context.
        """
        logger.debug(f"[Node 4] Aggregating {len(state.tool_results)} tool results")
        
        if not state.tool_results:
            return state
        
        try:
            # Create message with tool results
            results_text = "Tool execution results:\n"
            for result in state.tool_results:
                results_text += f"- {result['tool_name']}: {result['result']}\n"
            
            # Add as tool message
            tool_msg = Message(
                thread_id=state.thread_id,
                role=MessageRole.TOOL,
                content=results_text,
                token_count=self.llm_manager.count_tokens(results_text)
            )
            
            state.add_message(tool_msg)
            
            # Clear tool results for next iteration
            state.tool_results.clear()
            
            logger.info("Tool results aggregated into conversation")
            
        except Exception as e:
            logger.error(f"Error in aggregate_results: {e}")
            state.set_error(str(e))
        
        return state
    
    async def _evaluate_state_node(self, state: WorkflowState) -> WorkflowState:
        """
        Node 5: Evaluate workflow state.
        
        Checks loop conditions, token budget, and error state.
        """
        logger.debug(f"[Node 5] Evaluating state (iteration {state.iteration_count})")
        
        try:
            # Check if can continue
            can_continue = state.can_continue_iteration()
            
            if not can_continue:
                logger.info(f"Cannot continue: {state.stop_reason}")
                state.should_continue = False
            else:
                # Increment iteration
                state.increment_iteration()
                logger.info(f"Proceeding to iteration {state.iteration_count}")
            
            # Save checkpoint
            await self._save_checkpoint(state)
            
        except Exception as e:
            logger.error(f"Error in evaluate_state: {e}")
            state.set_error(str(e))
        
        return state
    
    async def _decide_next_node(self, state: WorkflowState) -> WorkflowState:
        """
        Node 6: Decide next action.
        
        Determines whether to loop back or finish.
        """
        logger.debug("[Node 6] Deciding next action")
        
        try:
            # Check if there are pending tool calls that need execution
            if state.pending_tool_calls and state.should_continue:
                logger.info("Continuing loop for tool execution")
                return state
            
            # Check if LLM response indicates completion
            if state.current_response:
                # Simple heuristic: if no tool calls and response exists, we're done
                if not state.pending_tool_calls:
                    logger.info("No pending actions, marking for completion")
                    state.should_continue = False
                    state.stop_reason = "task_complete"
            
        except Exception as e:
            logger.error(f"Error in decide_next: {e}")
            state.set_error(str(e))
        
        return state
    
    def _should_continue(self, state: WorkflowState) -> str:
        """
        Conditional edge function.
        
        Returns:
            "continue" to loop back, "finish" to end
        """
        if state.should_continue and state.iteration_count < state.max_iterations:
            return "continue"
        return "finish"
    
    async def _finalize_response_node(self, state: WorkflowState) -> WorkflowState:
        """
        Node 7: Finalize response.
        
        Prepares final response and saves to database.
        """
        logger.debug("[Node 7] Finalizing response")
        
        try:
            # Add assistant message to conversation
            if state.current_response:
                assistant_msg = Message(
                    thread_id=state.thread_id,
                    role=MessageRole.ASSISTANT,
                    content=state.current_response,
                    token_count=self.llm_manager.count_tokens(state.current_response)
                )
                
                # Save to database
                await self.db_manager.create_message(assistant_msg)
                state.add_message(assistant_msg)
                
                logger.info("Response finalized and saved")
            
            # Update thread metadata
            thread = await self.db_manager.get_conversation_thread(state.thread_id)
            if thread:
                thread.message_count = len(state.messages)
                thread.total_tokens_used = state.total_tokens_used
                await self.db_manager.update_conversation_thread(thread)
            
        except Exception as e:
            logger.error(f"Error in finalize_response: {e}")
            state.set_error(str(e))
        
        return state
    
    def _get_tools_info(self) -> str:
        """Get formatted information about available tools."""
        all_tools = self.mcp_client.get_all_tools()
        
        if not all_tools:
            return ""
        
        info_lines = []
        for server_name, tools in all_tools.items():
            for tool in tools:
                tool_name = f"{server_name}.{tool.get('name', 'unknown')}"
                description = tool.get('description', 'No description')
                info_lines.append(f"- {tool_name}: {description}")
        
        return "\n".join(info_lines)
    
    def _parse_tool_calls(self, state: WorkflowState, response: str) -> None:
        """Parse tool calls from LLM response."""
        import json
        import re
        
        # Pattern 1: TOOL_CALL: <name> <json>
        # Pattern 2: TOOL_CALL <name> <json>
        # Pattern 3: Use tool: <name> with arguments: <json>
        
        lines = response.split("\n")
        
        for line in lines:
            line_stripped = line.strip()
            
            # Try pattern 1 and 2: TOOL_CALL: or TOOL_CALL
            if "TOOL_CALL" in line_stripped.upper():
                try:
                    # Remove "TOOL_CALL:" or "TOOL_CALL" prefix
                    cleaned = re.sub(r'^TOOL_CALL:?\s*', '', line_stripped, flags=re.IGNORECASE)
                    
                    # Try to split tool name and JSON arguments
                    # Look for JSON object starting with {
                    json_start = cleaned.find('{')
                    if json_start > 0:
                        tool_name = cleaned[:json_start].strip()
                        json_str = cleaned[json_start:]
                        arguments = json.loads(json_str)
                        state.add_tool_call(tool_name, arguments)
                        logger.info(f"📋 Parsed tool call: {tool_name} with args: {arguments}")
                    else:
                        # Try space-separated format
                        parts = cleaned.split(maxsplit=1)
                        if len(parts) == 2:
                            tool_name = parts[0]
                            arguments = json.loads(parts[1])
                            state.add_tool_call(tool_name, arguments)
                            logger.info(f"📋 Parsed tool call: {tool_name} with args: {arguments}")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to parse tool call from line '{line_stripped}': {e}")
    
    async def _save_tool_execution(
        self,
        state: WorkflowState,
        tool_name: str,
        arguments: Dict[str, Any],
        result: Any
    ) -> None:
        """Save tool execution to database."""
        try:
            # Get last message ID (for linking)
            message_id = state.messages[-1].id if state.messages else str(uuid.uuid4())
            
            execution = ToolExecution(
                message_id=message_id,
                tool_name=tool_name,
                input_params=arguments,
                output_result=result if isinstance(result, dict) else {"result": str(result)},
                status=ToolExecutionStatus.SUCCESS if "error" not in result else ToolExecutionStatus.ERROR,
                error_message=result.get("error") if isinstance(result, dict) else None
            )
            
            await self.db_manager.create_tool_execution(execution)
            logger.debug(f"Tool execution logged: {tool_name}")
            
        except Exception as e:
            logger.warning(f"Failed to save tool execution: {e}")
    
    async def _save_checkpoint(self, state: WorkflowState) -> None:
        """Save workflow checkpoint to database."""
        try:
            from ..database.models import GraphCheckpoint
            
            checkpoint = GraphCheckpoint(
                thread_id=state.thread_id,
                state_data=state.to_dict()
            )
            
            await self.db_manager.create_checkpoint(checkpoint)
            
            state.graph_checkpoint_id = checkpoint.checkpoint_id
            state.last_checkpoint_time = datetime.now()
            
            logger.debug(f"Checkpoint saved: {checkpoint.checkpoint_id}")
            
        except Exception as e:
            logger.warning(f"Failed to save checkpoint: {e}")
    
    async def run_workflow(
        self,
        thread_id: str,
        user_message: str,
        max_iterations: int = 10
    ) -> WorkflowState:
        """
        Run the agentic workflow for a user message.
        
        Args:
            thread_id: Conversation thread ID
            user_message: User's input message
            max_iterations: Maximum loop iterations
            
        Returns:
            Final workflow state
        """
        logger.info(f"Starting workflow for thread {thread_id}")
        
        try:
            # Load existing messages
            messages = await self.db_manager.get_messages_for_thread(thread_id)
            
            # Create initial state
            state = WorkflowState(
                thread_id=thread_id,
                messages=messages,
                max_iterations=max_iterations
            )
            
            # Add user message
            user_msg = Message(
                thread_id=thread_id,
                role=MessageRole.USER,
                content=user_message,
                token_count=self.llm_manager.count_tokens(user_message)
            )
            
            await self.db_manager.create_message(user_msg)
            state.add_message(user_msg)
            
            # Run graph
            config = {"configurable": {"thread_id": thread_id}}
            result = await self.graph.ainvoke(state, config)
            
            # LangGraph returns a dict, convert back to WorkflowState if needed
            if isinstance(result, dict):
                # Extract the state data and reconstruct WorkflowState
                final_state = WorkflowState(
                    thread_id=result.get("thread_id", thread_id),
                    messages=result.get("messages", state.messages),
                    iteration_count=result.get("iteration_count", 0),
                    max_iterations=result.get("max_iterations", max_iterations),
                    total_tokens_used=result.get("total_tokens_used", 0),
                    token_budget=result.get("token_budget", 100000),
                    pending_tool_calls=result.get("pending_tool_calls", []),
                    tool_results=result.get("tool_results", []),
                    current_response=result.get("current_response"),
                    response_metadata=result.get("response_metadata", {}),
                    should_continue=result.get("should_continue", True),
                    stop_reason=result.get("stop_reason"),
                    use_cache=result.get("use_cache", False),
                    cache_metadata=result.get("cache_metadata", {}),
                    error=result.get("error"),
                    retry_count=result.get("retry_count", 0),
                    long_term_summary=result.get("long_term_summary"),
                )
                final_state.short_term_context = result.get("short_term_context", [])
            else:
                final_state = result
            
            logger.info(
                f"Workflow completed: {final_state.iteration_count} iterations, "
                f"{final_state.total_tokens_used} tokens"
            )
            
            return final_state
            
        except Exception as e:
            logger.error(f"Workflow error: {e}")
            raise
