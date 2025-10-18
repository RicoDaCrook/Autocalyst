"""
LLM Pipeline for Conversation Orchestrator
Handles GPT-4 streaming, prompt assembly, and response generation
"""

from typing import List, Dict, AsyncGenerator
from openai import AsyncOpenAI
import os
import json


class LLMPipeline:
    """
    LLM Pipeline for conversational AI

    Features:
    - GPT-4 Turbo streaming (NFR-002: Response streaming)
    - Prompt assembly with conversation context
    - Function calling for booking/handover
    - Temperature control
    """

    def __init__(self):
        self.client = AsyncOpenAI(api_key=os.getenv('OPENAI_API_KEY', ''))
        self.model = os.getenv('OPENAI_MODEL', 'gpt-4-turbo-preview')
        self.temperature = float(os.getenv('OPENAI_TEMPERATURE', '0.7'))

    async def generate_response(
        self,
        conversation_history: List[Dict[str, str]],
        system_prompt: str,
        phase: str,
        lead_context: Dict[str, str] = None,
        stream: bool = True
    ) -> AsyncGenerator[str, None]:
        """
        Generate AI response using GPT-4

        Args:
            conversation_history: List of {"role": "user"/"assistant", "content": "..."}
            system_prompt: System prompt for current conversation phase
            phase: Current conversation phase (GREETING, QUALIFICATION, etc.)
            lead_context: Lead information (first_name, company, etc.)
            stream: Whether to stream response (default: True)

        Yields:
            Response chunks (if streaming) or complete response
        """
        # Assemble messages
        messages = [{"role": "system", "content": system_prompt}]

        # Add lead context as system message
        if lead_context:
            context_str = self._format_lead_context(lead_context)
            messages.append({"role": "system", "content": f"Lead Context: {context_str}"})

        # Add conversation history
        messages.extend(conversation_history)

        # Define function tools (for booking, handover, opt-out detection)
        tools = self._get_function_tools(phase)

        if stream:
            # Streaming response (NFR-002: Response streaming for real-time feel)
            async for chunk in await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                tools=tools if tools else None,
                stream=True
            ):
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        else:
            # Non-streaming response
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                tools=tools if tools else None,
                stream=False
            )
            yield response.choices[0].message.content

    def _format_lead_context(self, lead_context: Dict[str, str]) -> str:
        """Format lead context for system prompt"""
        parts = []
        if lead_context.get('first_name'):
            parts.append(f"Name: {lead_context['first_name']}")
        if lead_context.get('company'):
            parts.append(f"Company: {lead_context['company']}")
        if lead_context.get('dealer_name'):
            parts.append(f"Dealer: {lead_context['dealer_name']}")
        return ", ".join(parts) if parts else "No additional context"

    def _get_function_tools(self, phase: str) -> List[Dict]:
        """
        Get function tools for GPT-4 function calling

        Available in specific phases:
        - BOOKING: book_appointment
        - QUALIFICATION: request_handover
        - Any phase: detect_opt_out
        """
        tools = []

        if phase == 'BOOKING':
            tools.append({
                "type": "function",
                "function": {
                    "name": "book_appointment",
                    "description": "Book an appointment for the lead with the dealer",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "preferred_date": {
                                "type": "string",
                                "description": "Preferred appointment date (ISO 8601 format)"
                            },
                            "preferred_time": {
                                "type": "string",
                                "description": "Preferred time slot (e.g. 'morning', 'afternoon')"
                            },
                            "notes": {
                                "type": "string",
                                "description": "Additional notes or preferences"
                            }
                        },
                        "required": ["preferred_date"]
                    }
                }
            })

        if phase in ['QUALIFICATION', 'OBJECTION_HANDLING']:
            tools.append({
                "type": "function",
                "function": {
                    "name": "request_handover",
                    "description": "Request handover to human SDR/BDR for complex objections or high-value leads",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "reason": {
                                "type": "string",
                                "description": "Reason for handover request"
                            },
                            "context": {
                                "type": "string",
                                "description": "Conversation context to pass to human agent"
                            }
                        },
                        "required": ["reason"]
                    }
                }
            })

        # Opt-out detection available in all phases
        tools.append({
            "type": "function",
            "function": {
                "name": "detect_opt_out",
                "description": "Mark lead as opt-out if they explicitly request to be removed from call list",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "confidence": {
                            "type": "number",
                            "description": "Confidence score (0.0-1.0) that this is a genuine opt-out request"
                        }
                    },
                    "required": ["confidence"]
                }
            }
        })

        return tools if tools else None

    async def detect_intent(
        self,
        user_utterance: str,
        conversation_history: List[Dict[str, str]]
    ) -> Dict[str, any]:
        """
        Detect user intent from utterance

        Returns:
            {
                "intent": "booking" | "objection" | "opt_out" | "callback" | "qualified" | "disqualified",
                "confidence": 0.0-1.0,
                "entities": {...}
            }
        """
        # Simplified intent detection for M1
        # TODO: Replace with fine-tuned classification model

        intent_prompt = f"""
        Analyze the following user utterance and determine the primary intent.

        Conversation context: {json.dumps(conversation_history[-3:] if len(conversation_history) > 3 else conversation_history)}

        User utterance: "{user_utterance}"

        Return JSON with:
        - intent: "booking" | "objection" | "opt_out" | "callback" | "qualified" | "disqualified" | "unknown"
        - confidence: 0.0-1.0
        - entities: {{}}  (any extracted entities like dates, times, etc.)
        """

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are an intent classification system. Return only valid JSON."},
                {"role": "user", "content": intent_prompt}
            ],
            temperature=0.0,  # Deterministic for classification
            response_format={"type": "json_object"}
        )

        try:
            result = json.loads(response.choices[0].message.content)
            return result
        except json.JSONDecodeError:
            return {"intent": "unknown", "confidence": 0.0, "entities": {}}

    async def summarize_conversation(
        self,
        conversation_history: List[Dict[str, str]]
    ) -> str:
        """
        Generate conversation summary for transcript_summary field

        Used when completing a call to emit final event
        """
        summary_prompt = f"""
        Summarize the following conversation in 2-3 concise sentences.
        Focus on: qualification status, key objections, outcome.

        Conversation:
        {json.dumps(conversation_history, indent=2)}
        """

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are a conversation summarization system."},
                {"role": "user", "content": summary_prompt}
            ],
            temperature=0.3,
            max_tokens=150
        )

        return response.choices[0].message.content.strip()
