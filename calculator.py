from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pathlib import Path
import operator

app = FastAPI(title="Calculator API")

# Mount static files
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")


class CalculationRequest(BaseModel):
    expression: str


class CalculationResponses(BaseModel):
    expression: str
    result: float


@app.post("/api/calc")
async def calculate(request: CalculationRequest) -> CalculationResponses:
    """         
    Evaluate a mathematical expression and return the result.
    Supports: +, -, *, /, **, //, %
    """
    try:
        # Sanitize input - only allow numbers and operators
        allowed_chars = set("0123456789+-*/%() .")
        if not all(c in allowed_chars for c in request.expression):
            raise ValueError("Invalid characters in expression")
        
        # Evaluate the expression safely
        result = eval(request.expression)
        
        # Ensure result is numeric
        if not isinstance(result, (int, float)):
            raise ValueError("Expression must evaluate to a number")
        
        return CalculationResponses(expression=request.expression, result=float(result))
    
    except ZeroDivisionError:
        raise HTTPException(status_code=400, detail="Division by zero")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid expression: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    print("Calculator running at http://localhost:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)