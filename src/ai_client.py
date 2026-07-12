#!/usr/bin/env python3
"""
ai_client.py - Provider-agnostic AI integration gateway for selfhunt.
Parses raw text/voice logs and OCRs workout images into structured data.
"""
import os
import json
import base64
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv

load_dotenv()

# Schema description for the parser output
PARSED_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "workouts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "exercise_name": {"type": "string", "description": "Standardized exercise name like Bench Press, Squat, Bicep Curl"},
                    "equipment_type": {"type": "string", "enum": ["barbell", "dumbbell", "kettlebell", "bodyweight", "cable", "machine"]},
                    "weight": {"type": "number", "description": "Weight lifted (float)"},
                    "barbell_weight_included": {"type": "boolean", "description": "Is the bar weight included in the total (usually true for barbells, false otherwise)"},
                    "set_number": {"type": "integer", "description": "Set number starting at 1"},
                    "reps": {"type": "integer", "description": "Number of repetitions"},
                    "rir": {"type": "number", "description": "Reps in Reserve (float, e.g. 0.0 to 5.0). If RPE is mentioned (e.g. RPE 8), calculate RIR as 10 - RPE."},
                    "rpe": {"type": "number", "description": "Rate of Perceived Exertion (float, e.g. 5.0 to 10.0). If RIR is mentioned, calculate RPE as 10 - RIR."},
                    "notes": {"type": "string", "description": "Any comments or variations mentioned"}
                },
                "required": ["exercise_name", "equipment_type", "weight", "reps"]
            }
        },
        "cardio": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "activity_type": {"type": "string", "description": "Activity like Running, Cycling, Swimming, Walking, Rowing"},
                    "duration_minutes": {"type": "number", "description": "Duration of the activity in minutes"},
                    "distance_km": {"type": "number", "description": "Distance traveled in kilometers or miles"},
                    "avg_heart_rate": {"type": "integer", "description": "Average heart rate in bpm"},
                    "calories_burned": {"type": "number", "description": "Calories burned"},
                    "notes": {"type": "string", "description": "Any details like terrain, split times, or feelings"}
                },
                "required": ["activity_type", "duration_minutes"]
            }
        },
        "metrics": {
            "type": "object",
            "properties": {
                "morning_weight_kg": {"type": "number", "description": "Body weight recorded in morning"},
                "steps": {"type": "integer", "description": "Total steps walked"},
                "sleep_hours": {"type": "number", "description": "Sleep duration in hours"},
                "sleep_score": {"type": "integer", "description": "Garmin/Fitbit sleep score (1-100)"},
                "resting_heart_rate": {"type": "integer", "description": "Resting heart rate in bpm"},
                "neck_cm": {"type": "number"},
                "chest_cm": {"type": "number"},
                "waist_cm": {"type": "number"},
                "hips_cm": {"type": "number"},
                "bicep_l_cm": {"type": "number"},
                "bicep_r_cm": {"type": "number"},
                "thigh_l_cm": {"type": "number"},
                "thigh_r_cm": {"type": "number"},
                "calf_l_cm": {"type": "number"},
                "calf_r_cm": {"type": "number"},
                "notes": {"type": "string", "description": "Notes regarding sleep, body fat, or measurements"}
            }
        }
    }
}

SYSTEM_PROMPT = """
You are an expert fitness transcription and parser assistant for 'selfhunt'.
Your job is to read unstructured text notes or OCR transcripts of physical workout logs, cardio logs, and daily health metrics, and convert them into structured JSON that matches the provided schema.

Strict Rules:
1. Standardize exercise names (e.g., 'bench', 'flat bench' -> 'Bench Press').
2. Parse equipment variations: 'dumbbells'/'db' -> equipment_type='dumbbell'; 'barbell'/'bb' -> equipment_type='barbell'; 'kettlebell'/'kb' -> equipment_type='kettlebell'; 'bodyweight'/'bw' -> equipment_type='bodyweight'.
3. For barbell exercises (like Squats, Bench Press, Deadlifts, Overhead Press), weight is almost always listed as the total weight including the standard barbell (usually 20kg or 45lbs). Ensure 'barbell_weight_included' is set to true.
4. RIR (Reps in Reserve) and RPE (Rate of Perceived Exertion) are related: RIR = 10 - RPE. If the text says RPE 8, record RPE as 8.0 and RIR as 2.0. If the text says RIR 1, record RIR as 1.0 and RPE as 9.0.
5. If some measurements are provided (especially waist, chest, arms, legs on Sundays), extract them. For example 'waist: 34in' or 'waist 86.5cm'. Keep unit conversion in mind (convert inches to cm if settings require cm, but for parsing, just output the numeric value. Assume cm unless inches are explicitly specified. If inches are specified, convert: 1 inch = 2.54 cm).
6. Return a valid JSON object matching the schema. Do not return markdown, backticks, or other text outside of the JSON.
"""

class BaseLLMProvider(ABC):
    """Abstract interface representing a generic LLM service provider."""
    
    @abstractmethod
    def generate_json(self, prompt: str, system_prompt: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Send a prompt to the model and retrieve a structured JSON dictionary."""
        pass
        
    @abstractmethod
    def parse_image(self, image_path: str, system_prompt: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Send a local image to a multimodal model and retrieve parsed JSON metrics."""
        pass
        
    @abstractmethod
    def generate_text(self, prompt: str, system_prompt: str) -> str:
        """Send a text prompt to the model and retrieve a plain text response."""
        pass

class GeminiProvider(BaseLLMProvider):
    """Google Gemini API Provider using raw REST requests (avoids gRPC segfaults)."""
    
    def __init__(self, api_key: str, model_name: str = "gemini-3.5-flash"):
        self.api_key = api_key
        self.model_name = model_name
        
    def generate_json(self, prompt: str, system_prompt: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        import requests
        
        # Clean model name prefix if present
        model = self.model_name
        if model.startswith("models/"):
            model = model.replace("models/", "")
            
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.api_key}"
        
        headers = {
            "Content-Type": "application/json"
        }
        
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": prompt
                        }
                    ]
                }
            ],
            "systemInstruction": {
                "parts": [
                    {
                        "text": system_prompt
                    }
                ]
            },
            "generationConfig": {
                "responseMimeType": "application/json"
            }
        }
        
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            if response.status_code != 200:
                print(f"Gemini API error ({response.status_code}): {response.text}")
                return {"error": f"API error: {response.status_code}", "detail": response.text}
                
            res_json = response.json()
            candidates = res_json.get("candidates", [])
            if not candidates:
                return {"error": "No candidates returned", "raw": res_json}
                
            text_content = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
            return json.loads(text_content)
            
        except Exception as e:
            print(f"Gemini API REST request failed: {e}")
            return {"error": str(e)}

    def parse_image(self, image_path: str, system_prompt: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        import requests
        if not os.path.exists(image_path):
            return {"error": f"Image file not found at {image_path}"}
            
        with open(image_path, "rb") as f:
            base64_image = base64.b64encode(f.read()).decode('utf-8')
            
        mime_type = "image/jpeg" if image_path.lower().endswith(('.jpg', '.jpeg')) else "image/png"
        
        model = self.model_name
        if model.startswith("models/"):
            model = model.replace("models/", "")
            
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.api_key}"
        
        headers = {
            "Content-Type": "application/json"
        }
        
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": "OCR this image and structure the logs in JSON format matching the schema."
                        },
                        {
                            "inlineData": {
                                "mimeType": mime_type,
                                "data": base64_image
                            }
                        }
                    ]
                }
            ],
            "systemInstruction": {
                "parts": [
                    {
                        "text": system_prompt
                    }
                ]
            },
            "generationConfig": {
                "responseMimeType": "application/json"
            }
        }
        
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=60)
            if response.status_code != 200:
                print(f"Gemini API image parsing error ({response.status_code}): {response.text}")
                return {"error": f"API error: {response.status_code}", "detail": response.text}
                
            res_json = response.json()
            candidates = res_json.get("candidates", [])
            if not candidates:
                return {"error": "No candidates returned", "raw": res_json}
                
            text_content = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
            return json.loads(text_content)
            
        except Exception as e:
            print(f"Gemini API REST image request failed: {e}")
            return {"error": str(e)}

    def generate_text(self, prompt: str, system_prompt: str) -> str:
        model = self.model_name
        if model.startswith("models/"):
            model = model.replace("models/", "")
            
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.api_key}"
        
        headers = {
            "Content-Type": "application/json"
        }
        
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": prompt
                        }
                    ]
                }
            ],
            "systemInstruction": {
                "parts": [
                    {
                        "text": system_prompt
                    }
                ]
            }
        }
        
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            if response.status_code != 200:
                return f"Gemini API error ({response.status_code}): {response.text}"
                
            res_json = response.json()
            candidates = res_json.get("candidates", [])
            if not candidates:
                return "AI response empty."
                
            return candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
            
        except Exception as e:
            return f"Gemini API request failed: {e}"

class OpenAIProvider(BaseLLMProvider):
    """OpenAI API Provider."""
    
    def __init__(self, api_key: str, model_name: str = "gpt-4o-mini", base_url: Optional[str] = None):
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = base_url
        from openai import OpenAI
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def generate_json(self, prompt: str, system_prompt: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        try:
            # Use beta structure parameter if using actual OpenAI, else use standard system/user messages
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            content = response.choices[0].message.content
            return json.loads(content)
        except Exception as e:
            print(f"OpenAI completion failed: {e}")
            return {"error": str(e)}

    def parse_image(self, image_path: str, system_prompt: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        if not os.path.exists(image_path):
            return {"error": f"Image file not found at {image_path}"}
            
        with open(image_path, "rb") as f:
            base64_image = base64.b64encode(f.read()).decode('utf-8')
            
        mime_type = "image/jpeg" if image_path.lower().endswith(('.jpg', '.jpeg')) else "image/png"
        image_url = f"data:{mime_type};base64,{base64_image}"
        
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "OCR this image and structure the logs in JSON format matching the schema."},
                            {"type": "image_url", "image_url": {"url": image_url}}
                        ]
                    }
                ],
                response_format={"type": "json_object"}
            )
            content = response.choices[0].message.content
            return json.loads(content)
        except Exception as e:
            print(f"OpenAI Image Vision completion failed: {e}")
            return {"error": str(e)}

    def generate_text(self, prompt: str, system_prompt: str) -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ]
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"OpenAI error: {e}"

class HealthParser:
    """Gateway controller to load active provider and execute parsing tasks."""
    
    def __init__(self, settings_path: str = "settings.json", config_path: str = "config/ai_config.json"):
        self.settings = self._load_json(settings_path)
        self.config = self._load_json(config_path)
        self.provider = self._init_provider()
        
    def _load_json(self, path: str):
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _init_provider(self) -> BaseLLMProvider:
        # Get active provider from settings.json
        ai_settings = self.settings.get("ai", {})
        provider_name = ai_settings.get("active_provider", "openai_compatible").lower()
        
        # Get configuration profile for that provider from config/ai_config.json
        provider_config = self.config.get(provider_name, {})
        model_name = provider_config.get("model", "")
        base_url = provider_config.get("base_url")

        if provider_name == "gemini":
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise ValueError("GEMINI_API_KEY env variable is missing.")
            return GeminiProvider(api_key=api_key, model_name=model_name)
            
        elif provider_name == "openai":
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY env variable is missing.")
            return OpenAIProvider(api_key=api_key, model_name=model_name)
            
        elif provider_name == "anthropic":
            # We can proxy Anthropic requests or wrap it via OpenAI SDK if they support Anthropic endpoints,
            # or raise error if unsupported local client. Let's fallback to local OpenAI compatible setup.
            print("Anthropic provider selected; falling back to OpenAI compatible API wrapper.")
            api_key = os.getenv("ANTHROPIC_API_KEY") or "mock-key"
            return OpenAIProvider(api_key=api_key, model_name=model_name, base_url=base_url)
            
        else: # openai_compatible (local models like Ollama, LM Studio)
            api_key = os.getenv("OPENAI_API_KEY") or "local-key"
            url = base_url or "http://localhost:1234/v1"
            return OpenAIProvider(api_key=api_key, model_name=model_name, base_url=url)

    def parse_log_text(self, text: str) -> Dict[str, Any]:
        """Parse natural language notes into structured JSON logs."""
        print(f"Parsing raw text: '{text[:60]}...' using provider {self.provider.__class__.__name__}")
        schema_str = json.dumps(PARSED_JSON_SCHEMA, indent=2)
        full_system_prompt = f"{SYSTEM_PROMPT}\n\nYou MUST format your response as a valid JSON object matching this schema exactly:\n{schema_str}"
        return self.provider.generate_json(text, full_system_prompt, PARSED_JSON_SCHEMA)

    def parse_log_image(self, image_path: str) -> Dict[str, Any]:
        """Perform OCR on a physical journal page and return structured JSON logs."""
        print(f"OCRing and parsing image: {image_path} using provider {self.provider.__class__.__name__}")
        schema_str = json.dumps(PARSED_JSON_SCHEMA, indent=2)
        full_system_prompt = f"{SYSTEM_PROMPT}\n\nYou MUST format your response as a valid JSON object matching this schema exactly:\n{schema_str}"
        return self.provider.parse_image(image_path, full_system_prompt, PARSED_JSON_SCHEMA)

if __name__ == "__main__":
    # Test script if keys are loaded
    print("AI Client Initializing...")
    try:
        parser = HealthParser()
        test_input = "Flat bench press barbell 100kg for 3 sets of 5 reps at RIR 2. Did 10k steps today, morning weight was 79.1kg."
        result = parser.parse_log_text(test_input)
        print("Test parsing result:\n", json.dumps(result, indent=2))
    except Exception as e:
        print(f"Skipping test run: {e}. Provide correct API Keys or local base URL config in config/ai_config.json/.env to test.")
