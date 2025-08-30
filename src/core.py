import os
import warnings
from typing import List, Union, overload
from typing_extensions import Literal
from pydantic import BaseModel, Field
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage
from dotenv import load_dotenv

from .exceptions import VibesortError, ModelError, APIKeyError

# Load environment variables
load_dotenv()

# Suppress specific Google GenAI schema warnings
def _suppress_schema_warnings():
    """Suppress harmless schema warnings from Google GenAI provider."""
    warnings.filterwarnings(
        "ignore", 
        message=".*additionalProperties.*not supported in schema.*",
        category=UserWarning
    )

class VibesortIntRequest(BaseModel):
    """Request model for integer array sorting."""
    array: List[int] = Field(..., description="Array of integers to sort")
    order: Literal["asc", "desc"] = Field(default="asc", description="Sort order: ascending or descending")

class VibesortIntResponse(BaseModel):
    """Response model for integer array sorting."""
    sorted_array: List[int] = Field(..., description="The sorted array")

class VibesortGenericRequest(BaseModel):
    """Generic request model for sorting any type of array."""
    array: List[str] = Field(..., description="Array to sort")
    order: Literal["asc", "desc"] = Field(default="asc", description="Sort order: ascending or descending")
    sort_criteria: str = Field(default="", description="Optional criteria for sorting (e.g., 'by length', 'alphabetically', 'by value')")

class VibesortGenericResponse(BaseModel):
    """Generic response model for sorting any type of array.""" 
    sorted_array: List[str] = Field(..., description="The sorted array")

def _get_chat_model():
    """Initialize and return a chat model using environment variables."""
    model_name = os.getenv("VIBESORT_MODEL_NAME", "gpt-4o-mini")
    
    # Get API keys
    openai_key = os.getenv("OPENAI_API_KEY")
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    google_key = os.getenv("GOOGLE_API_KEY")
    generic_key = os.getenv("VIBESORT_API_KEY")
    
    if not any([openai_key, anthropic_key, google_key, generic_key]):
        available_keys = ["OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY", "VIBESORT_API_KEY"]
        raise APIKeyError(
            f"No API key found. Please set one of: {', '.join(available_keys)} in your .env file or environment variables."
        )
    
    try:
        # Determine provider based on model name first, then available API keys
        if "gpt" in model_name.lower() or "o1" in model_name.lower():
            api_key = openai_key or generic_key
            if not api_key:
                raise APIKeyError("OpenAI API key required for GPT models")
            model = init_chat_model(model_name, api_key=api_key, model_provider="openai")
            
        elif "claude" in model_name.lower():
            api_key = anthropic_key or generic_key
            if not api_key:
                raise APIKeyError("Anthropic API key required for Claude models")
            model = init_chat_model(model_name, api_key=api_key, model_provider="anthropic")
            
        elif "gemini" in model_name.lower() or model_name.startswith("models/"):
            api_key = google_key or generic_key
            if not api_key:
                raise APIKeyError("Google API key required for Gemini models")
            # Use proper model name for Google models
            if not model_name.startswith("models/"):
                model_name = f"models/{model_name}" if "gemini" in model_name else model_name
            model = init_chat_model(model_name, api_key=api_key, model_provider="google-genai")
            
        else:
            # Auto-detect based on available API keys
            if openai_key:
                model = init_chat_model(model_name, api_key=openai_key, model_provider="openai")
            elif anthropic_key:
                model = init_chat_model(model_name, api_key=anthropic_key, model_provider="anthropic")
            elif google_key:
                model = init_chat_model(model_name, api_key=google_key, model_provider="google-genai")
            elif generic_key:
                # Try OpenAI as default
                model = init_chat_model(model_name, api_key=generic_key, model_provider="openai")
            else:
                raise APIKeyError("No valid API key found")
            
        return model
    except Exception as e:
        raise ModelError(f"Failed to initialize model '{model_name}': {str(e)}")

def _create_sort_prompt(request_data: Union[VibesortIntRequest, VibesortGenericRequest]) -> str:
    """Create a prompt for the LLM to sort the array."""
    if isinstance(request_data, VibesortIntRequest):
        prompt = f"""
You are a sorting assistant. Sort the given array of integers.

Array to sort: {request_data.array}
Order: {request_data.order} (ascending or descending)

Please sort the array and return it in the exact format specified by the schema.
Make sure to return all elements from the original array, just reordered.
"""
    else:
        criteria_text = f"\nSorting criteria: {request_data.sort_criteria}" if request_data.sort_criteria else ""
        prompt = f"""
You are a sorting assistant. Sort the given array.

Array to sort: {request_data.array}
Order: {request_data.order} (ascending or descending){criteria_text}

Please sort the array and return it in the exact format specified by the schema.
Make sure to return all elements from the original array, just reordered.
If no specific sorting criteria is provided, use natural/logical ordering for the data type.
"""
    
    return prompt

# Function overloads for type hints
@overload
def vibesort(
    array: List[int], 
    order: Literal["asc", "desc"] = "asc",
    sort_criteria: str = ""
) -> List[int]: ...

@overload  
def vibesort(
    array: List[str],
    order: Literal["asc", "desc"] = "asc", 
    sort_criteria: str = ""
) -> List[str]: ...

def vibesort(
    array: Union[List[int], List[str]], 
    order: Literal["asc", "desc"] = "asc",
    sort_criteria: str = ""
) -> Union[List[int], List[str]]:
    """
    Sort an array using an LLM with structured output.
    
    Automatically detects whether you're sorting integers or strings and uses
    the appropriate model and processing.
    
    Args:
        array: List of integers or strings to sort
        order: Sort order, either "asc" (ascending) or "desc" (descending)
        sort_criteria: Optional criteria for string sorting (e.g., "by length", "alphabetically")
                      Ignored for integer arrays.
        
    Returns:
        List[int] or List[str]: The sorted array (same type as input)
        
    Raises:
        VibesortError: If sorting fails
        APIKeyError: If API key is not configured  
        ModelError: If model initialization fails
        
    Examples:
        >>> # Sort integers
        >>> vibesort([3, 1, 4, 1, 5])
        [1, 1, 3, 4, 5]
        
        >>> # Sort strings  
        >>> vibesort(["python", "ai", "sort"])
        ['ai', 'python', 'sort']
        
        >>> # Sort strings with criteria
        >>> vibesort(["python", "ai", "sort"], sort_criteria="by length")
        ['ai', 'sort', 'python']
    """
    if not array:
        return array
    
    # Suppress schema warnings for cleaner output
    _suppress_schema_warnings()
    
    # Auto-detect array type
    if all(isinstance(item, int) for item in array):
        return _vibesort_integers(array, order)
    elif all(isinstance(item, str) for item in array):
        return _vibesort_strings(array, order, sort_criteria)
    else:
        raise VibesortError(
            "Array must contain only integers or only strings. "
            f"Found mixed types: {set(type(item).__name__ for item in array)}"
        )


def _vibesort_integers(array: List[int], order: Literal["asc", "desc"]) -> List[int]:
    """Internal function to sort integers."""
    try:
        # Create request model
        request_data = VibesortIntRequest(array=array, order=order)
        
        # Get chat model
        model = _get_chat_model()
        
        # Set up structured output
        model_with_parser = model.with_structured_output(VibesortIntResponse)
        
        # Create prompt
        prompt = _create_sort_prompt(request_data)
        
        # Get response
        message = HumanMessage(content=prompt)
        response = model_with_parser.invoke([message])
        
        # Validate response
        if not isinstance(response, VibesortIntResponse):
            raise VibesortError("Invalid response format from model")
            
        if len(response.sorted_array) != len(array):
            raise VibesortError(f"Sorted array length ({len(response.sorted_array)}) doesn't match input length ({len(array)})")
            
        return response.sorted_array
        
    except (APIKeyError, ModelError):
        raise
    except Exception as e:
        raise VibesortError(f"Integer sorting failed: {str(e)}")


def _vibesort_strings(array: List[str], order: Literal["asc", "desc"], sort_criteria: str) -> List[str]:
    """Internal function to sort strings."""
    try:
        # Create request model
        request_data = VibesortGenericRequest(array=array, order=order, sort_criteria=sort_criteria)
        
        # Get chat model  
        model = _get_chat_model()
        
        # Set up structured output
        model_with_parser = model.with_structured_output(VibesortGenericResponse)
        
        # Create prompt
        prompt = _create_sort_prompt(request_data)
        
        # Get response
        message = HumanMessage(content=prompt)
        response = model_with_parser.invoke([message])
        
        # Validate response
        if not isinstance(response, VibesortGenericResponse):
            raise VibesortError("Invalid response format from model")
            
        if len(response.sorted_array) != len(array):
            raise VibesortError(f"Sorted array length ({len(response.sorted_array)}) doesn't match input length ({len(array)})")
            
        return response.sorted_array
        
    except (APIKeyError, ModelError):
        raise
    except Exception as e:
        raise VibesortError(f"String sorting failed: {str(e)}")
