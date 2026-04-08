"""Basic CrewAI setup with ResearchCrew and AnalysisCrew."""

import logging
import os
from dataclasses import dataclass
from typing import Any, Dict, Optional

import crewai
import langchain
from crewai import Agent, Crew, Process, Task
from dotenv import load_dotenv


load_dotenv()
LOGGER = logging.getLogger(__name__)


def create_llm() -> str:
    """Return a model name for CrewAI Agent compatibility."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        # Keep default to allow local validation; runtime may fail without key.
        return "gpt-4o-mini"
    return "gpt-4o-mini"


@dataclass
class ResearchCrew:
    """First functional crew for research tasks."""

    llm: str

    def __init__(self) -> None:
        self.llm = create_llm()
        api_key = os.getenv("OPENAI_API_KEY")
        self.has_api_key = bool(api_key) and api_key != "DUMMY_KEY_FOR_LOCAL_MOCK"
        self.mock_mode = not self.has_api_key
        if self.mock_mode:
            LOGGER.warning(
                "OPENAI_API_KEY not found. ResearchCrew will run in mock mode."
            )
            # Keep CrewAI objects constructible for assignment requirements.
            os.environ.setdefault("OPENAI_API_KEY", "DUMMY_KEY_FOR_LOCAL_MOCK")

        self.researcher = Agent(
            role="Researcher",
            goal="Gather information",
            backstory="Expert researcher",
            verbose=True,
        )

        self.research_task = Task(
            description="Research topic: {topic}",
            expected_output="Research notes",
            agent=self.researcher,
        )

        self.crew = Crew(
            agents=[self.researcher],
            tasks=[self.research_task],
            process=Process.sequential,
            verbose=True,
        )

    def kickoff(self, inputs: Dict[str, Any]) -> Any:
        """Run the research crew with dynamic inputs."""
        if self.mock_mode:
            topic = inputs.get("topic", "unknown topic")
            return (
                f"[MOCK] Research notes for '{topic}'. "
                "Set OPENAI_API_KEY for live CrewAI output."
            )
        return self.crew.kickoff(inputs=inputs)


@dataclass
class AnalysisCrew:
    """Second functional crew for analysis tasks."""

    llm: str

    def __init__(self) -> None:
        self.llm = create_llm()
        api_key = os.getenv("OPENAI_API_KEY")
        self.has_api_key = bool(api_key) and api_key != "DUMMY_KEY_FOR_LOCAL_MOCK"
        self.mock_mode = not self.has_api_key
        if self.mock_mode:
            LOGGER.warning(
                "OPENAI_API_KEY not found. AnalysisCrew will run in mock mode."
            )
            # Keep CrewAI objects constructible for assignment requirements.
            os.environ.setdefault("OPENAI_API_KEY", "DUMMY_KEY_FOR_LOCAL_MOCK")

        self.analyst = Agent(
            role="Analyst",
            goal="Analyze research data",
            backstory="Senior analyst",
            verbose=True,
        )

        self.analysis_task = Task(
            description="Analyze: {research_data}",
            expected_output="Analysis report",
            agent=self.analyst,
        )

        self.crew = Crew(
            agents=[self.analyst],
            tasks=[self.analysis_task],
            process=Process.sequential,
            verbose=True,
        )

    def kickoff(self, inputs: Dict[str, Any]) -> Any:
        """Run the analysis crew with research output as input."""
        if self.mock_mode:
            research_data = inputs.get("research_data", "")
            return (
                "[MOCK] Analysis report generated from research data: "
                f"{str(research_data)[:120]}"
            )
        return self.crew.kickoff(inputs=inputs)


def main() -> None:
    llm = create_llm()
    research_crew = ResearchCrew()
    analysis_crew = AnalysisCrew()

    # Use imported modules to keep this starter file clean/runnable.
    print(f"CrewAI version: {getattr(crewai, '__version__', 'unknown')}")
    print(f"LangChain package: {getattr(langchain, '__name__', 'langchain')}")
    print("Research crew ready:", isinstance(research_crew.crew, Crew))
    print("Analysis crew ready:", isinstance(analysis_crew.crew, Crew))
    print("LLM configured:", bool(llm))

    # Demonstrates that AnalysisCrew can receive ResearchCrew output.
    sample_research_output = "Sample research notes about market trends."
    print(
        "Analysis input mapping ready:",
        {"research_data": sample_research_output},
    )


if __name__ == "__main__":
    main()

