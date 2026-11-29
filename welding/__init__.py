"""
Data Mining Agent Framework
Main entry file
"""

from typing import List, Optional, Union
from .layered_models import (
    ExtractionWorkflowState,
    DeepNestedResultItem,
)
from .layered_workflow import create_layered_workflow
from .llm_utils import load_raw_input_from_file
from langchain_community.chat_models.tongyi import ChatTongyi


class DataMiningAgent:
    """
    Data Mining Agent

    Usage:
    agent = DataMiningAgent()
    result = agent.run("raw text content")
    """

    def __init__(self, llm=None):
        """
        Initialize agent

        Args:
            llm: Optional LLM instance (for actual extraction)
        """
        self.llm = llm
        self.graph = create_layered_workflow(llm=llm)

    def run(self, text: Union[str, List[str]]) -> ExtractionWorkflowState:
        """
        Run agent to extract data

        Args:
            text: Raw text, or a list of base64-encoded page images

        Returns:
            ExtractionWorkflowState: Complete extraction result state
        """
        # Initialize state
        initial_state = ExtractionWorkflowState(raw_text=text)

        # Run graph
        result_dict = self.graph.invoke(initial_state)

        # Convert dict to ExtractionWorkflowState object
        final_state = ExtractionWorkflowState(**result_dict)

        return final_state

    def run_file(self, file_path: str) -> ExtractionWorkflowState:
        """
        Run agent from a local file path.

        Text files are loaded as plain text.
        PDF files are converted to base64-encoded page images.
        """
        return self.run(load_raw_input_from_file(file_path))

    def get_final_result(self, state: ExtractionWorkflowState) -> Optional[list]:
        """Get final extraction result"""
        return state.final_result


def run_demo():
    """Run demo"""
    print("=" * 60)
    print("Data Mining Agent Demo")
    print("=" * 60)

    # Sample welding data
    sample_text = """
    Welding Procedure Qualification Report

    Base Material Grade: Q345R
    Filler Material Grade: ER50-6, H08MnA
    Welding Method: SMAW

    Sample 1: Base material thickness 20mm, using ER50-6 filler, welding current 120A, room temperature test
    - Base material tensile strength: 490MPa
    - Base material yield strength: 345MPa
    - Filler material tensile strength: 500MPa

    Sample 2: Base material thickness 30mm, using H08MnA filler, welding current 150A, low temperature test
    - Base material tensile strength: 510MPa
    - Base material yield strength: 360MPa
    - Filler material tensile strength: 520MPa
    """

    # Create agent (without LLM, using mock data)
    agent = DataMiningAgent()

    # Run extraction
    result = agent.run(sample_text)

    # Output result
    print("\n" + "=" * 60)
    print("Extraction Result")
    print("=" * 60)

    # Final result
    if result.final_result:
        print(f"\n[Final Result]")
        print(f"Total samples: {len(result.final_result)}")

        for i, item in enumerate(result.final_result):
            print(f"\n  Sample {i+1}:")
            print(f"    - Base Material: {item.base_material}")
            print(f"    - Welding Method: {item.welding_method}")
            print(f"    - Filler Material: {item.filler_material}")
            print(f"    - Tensile Strength: {item.tensile_strength}")
            print(f"    - Yield Strength: {item.yield_strength}")

    # Completion status
    print(f"\n[Status]")
    print(f"Extraction Completed: {result.extraction_completed}")
    if result.error_message:
        print(f"Error Message: {result.error_message}")


if __name__ == "__main__":
    run_demo()
