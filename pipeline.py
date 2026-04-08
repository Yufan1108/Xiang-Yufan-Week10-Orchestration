"""Pipeline orchestrator for Research and Analysis crews."""

import argparse
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from pydantic import ValidationError
from crews import AnalysisCrew, ResearchCrew


def setup_logging() -> None:
    """Configure basic logging for pipeline stage tracking."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


class PipelineOrchestrator:
    """Coordinates crew execution across pipeline stages."""

    def __init__(
        self,
        research_crew: ResearchCrew,
        analysis_crew: AnalysisCrew,
    ) -> None:
        self.research_crew = research_crew
        self.analysis_crew = analysis_crew
        self.logger = logging.getLogger(self.__class__.__name__)
        self.checkpoint_manager = CheckpointManager()

    def _cleanup_on_critical_failure(self, failed_stage: str) -> None:
        """Cleanup stale downstream checkpoints after critical failure."""
        self.logger.error("Critical failure at stage '%s'. Running cleanup.", failed_stage)
        if failed_stage == "research":
            self.checkpoint_manager.remove_stage("analysis")

    def _raise_pipeline_error(self, stage_name: str, exc: Exception) -> None:
        """Create a clear error message and re-raise."""
        error_message = (
            f"Pipeline failed at '{stage_name}' stage: {type(exc).__name__}: {exc}"
        )
        raise RuntimeError(error_message) from exc

    def _execute_with_retry(
        self,
        crew: Any,
        inputs: Dict[str, Any],
        max_retries: int = 3,
        delay: int = 2,
    ) -> Any:
        """Execute crew kickoff with exponential-backoff retry."""
        attempt = 0
        while attempt < max_retries:
            try:
                return crew.kickoff(inputs=inputs)
            except (ConnectionError, TimeoutError) as exc:
                attempt += 1
                if attempt >= max_retries:
                    self.logger.exception(
                        "Crew execution failed after %s attempts.", max_retries
                    )
                    raise

                wait_seconds = delay * (2 ** (attempt - 1))
                self.logger.warning(
                    "Transient error on attempt %s/%s: %s. Retrying in %ss.",
                    attempt,
                    max_retries,
                    exc,
                    wait_seconds,
                )
                time.sleep(wait_seconds)

    def run_pipeline(self, topic: str, resume: bool = True) -> Dict[str, Optional[Any]]:
        """Run end-to-end pipeline stages sequentially with optional resume."""
        if not resume:
            self.logger.info("Resume disabled: clearing existing checkpoints.")
            self.checkpoint_manager.clear_checkpoints()

        checkpoints = self.checkpoint_manager.load_checkpoints()

        if resume and self.checkpoint_manager.is_stage_completed("research", checkpoints):
            self.logger.info("Stage 1: Research skipped (already completed checkpoint).")
            print("[SKIPPED] Research stage (checkpoint found)")
            research_output = checkpoints["research"]["data"]
        else:
            try:
                self.logger.info("Stage 1: Research started for topic=%s", topic)
                print(f"[STARTED] Research stage for topic: {topic}")
                research_output = self._execute_with_retry(
                    crew=self.research_crew,
                    inputs={"topic": topic},
                )
                self.checkpoint_manager.save_checkpoint(
                    stage_name="research",
                    data=research_output,
                    status="completed",
                )
                self.logger.info("Stage 1: Research completed")
                print("[COMPLETED] Research stage")
            except (ConnectionError, TimeoutError) as exc:
                self.checkpoint_manager.save_checkpoint(
                    stage_name="research",
                    data={"topic": topic},
                    status="failed",
                    error=f"Transient API error: {exc}",
                )
                self._cleanup_on_critical_failure("research")
                self._raise_pipeline_error("research", exc)
            except ValidationError as exc:
                self.checkpoint_manager.save_checkpoint(
                    stage_name="research",
                    data={"topic": topic},
                    status="failed",
                    error=f"Validation error: {exc}",
                )
                self._cleanup_on_critical_failure("research")
                self._raise_pipeline_error("research", exc)
            except Exception as exc:
                self.checkpoint_manager.save_checkpoint(
                    stage_name="research",
                    data={"topic": topic},
                    status="failed",
                    error=f"Unhandled error: {exc}",
                )
                self._cleanup_on_critical_failure("research")
                self._raise_pipeline_error("research", exc)

        checkpoints = self.checkpoint_manager.load_checkpoints()
        if resume and self.checkpoint_manager.is_stage_completed("analysis", checkpoints):
            self.logger.info("Stage 2: Analysis skipped (already completed checkpoint).")
            print("[SKIPPED] Analysis stage (checkpoint found)")
            analysis_output = checkpoints["analysis"]["data"]
        else:
            try:
                self.logger.info("Stage 2: Analysis started")
                print("[STARTED] Analysis stage")
                analysis_output = self._execute_with_retry(
                    crew=self.analysis_crew,
                    inputs={"research_data": str(research_output)},
                )
                self.checkpoint_manager.save_checkpoint(
                    stage_name="analysis",
                    data=analysis_output,
                    status="completed",
                )
                self.logger.info("Stage 2: Analysis completed")
                print("[COMPLETED] Analysis stage")
            except (ConnectionError, TimeoutError) as exc:
                self.checkpoint_manager.save_checkpoint(
                    stage_name="analysis",
                    data={"research_data": str(research_output)},
                    status="failed",
                    error=f"Transient API error: {exc}",
                )
                self._cleanup_on_critical_failure("analysis")
                self._raise_pipeline_error("analysis", exc)
            except ValidationError as exc:
                self.checkpoint_manager.save_checkpoint(
                    stage_name="analysis",
                    data={"research_data": str(research_output)},
                    status="failed",
                    error=f"Validation error: {exc}",
                )
                self._cleanup_on_critical_failure("analysis")
                self._raise_pipeline_error("analysis", exc)
            except Exception as exc:
                self.checkpoint_manager.save_checkpoint(
                    stage_name="analysis",
                    data={"research_data": str(research_output)},
                    status="failed",
                    error=f"Unhandled error: {exc}",
                )
                self._cleanup_on_critical_failure("analysis")
                self._raise_pipeline_error("analysis", exc)

        self.logger.info("Pipeline completed")
        print("[COMPLETED] Pipeline")
        return {
            "topic": topic,
            "research_output": research_output,
            "analysis_output": analysis_output,
            "final_result": analysis_output,
        }


class CheckpointManager:
    """Persists pipeline stage outputs to checkpoint.json."""

    def __init__(self, file_path: str = "checkpoint.json") -> None:
        self.file_path = Path(file_path)

    def load_checkpoints(self) -> Dict[str, Dict[str, Any]]:
        """Load checkpoint data from disk."""
        if not self.file_path.exists():
            return {}

        with self.file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
            if isinstance(data, dict):
                return data
            return {}

    def save_checkpoint(
        self,
        stage_name: str,
        data: Any,
        status: str = "completed",
        error: Optional[str] = None,
    ) -> None:
        """Save a stage checkpoint with data, timestamp, status, and optional error."""
        checkpoints = self.load_checkpoints()
        stage_record: Dict[str, Any] = {
            "data": data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": status,
        }
        if error:
            stage_record["error"] = error
        checkpoints[stage_name] = stage_record
        with self.file_path.open("w", encoding="utf-8") as file:
            json.dump(checkpoints, file, ensure_ascii=True, indent=2, default=str)

    def clear_checkpoints(self) -> None:
        """Clear all checkpoints."""
        if self.file_path.exists():
            self.file_path.unlink()

    def remove_stage(self, stage_name: str) -> None:
        """Remove a single stage checkpoint when cleanup is needed."""
        checkpoints = self.load_checkpoints()
        if stage_name in checkpoints:
            del checkpoints[stage_name]
            with self.file_path.open("w", encoding="utf-8") as file:
                json.dump(checkpoints, file, ensure_ascii=True, indent=2, default=str)

    def is_stage_completed(
        self,
        stage_name: str,
        checkpoints: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> bool:
        """Return True when stage status is marked completed."""
        checkpoint_data = checkpoints if checkpoints is not None else self.load_checkpoints()
        stage_data = checkpoint_data.get(stage_name, {})
        return stage_data.get("status") == "completed"


def main() -> None:
    """Entry point for running the pipeline orchestrator."""
    setup_logging()
    logger = logging.getLogger("main")
    parser = argparse.ArgumentParser(description="Run research-analysis pipeline.")
    parser.add_argument(
        "--topic",
        type=str,
        default="AI trends",
        help="Topic to research and analyze.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from completed checkpoints if available.",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Force rerun from scratch and ignore existing checkpoints.",
    )
    args = parser.parse_args()

    resume = args.resume and not args.no_resume
    if not args.resume and not args.no_resume:
        resume = True

    logger.info("Initializing crews...")
    research_crew = ResearchCrew()
    analysis_crew = AnalysisCrew()
    orchestrator = PipelineOrchestrator(
        research_crew=research_crew,
        analysis_crew=analysis_crew,
    )

    try:
        result = orchestrator.run_pipeline(topic=args.topic, resume=resume)
        output_path = Path("pipeline_result.json")
        with output_path.open("w", encoding="utf-8") as file:
            json.dump(result, file, ensure_ascii=True, indent=2, default=str)

        logger.info("Pipeline finished successfully.")
        print("\n=== Execution Summary ===")
        print(f"Topic: {args.topic}")
        print(f"Resume mode: {resume}")
        print("Status: SUCCESS")
        print(f"Result saved to: {output_path}")
    except Exception as exc:
        logger.exception("Pipeline execution failed: %s", exc)
        print("\n=== Execution Summary ===")
        print(f"Topic: {args.topic}")
        print(f"Resume mode: {resume}")
        print("Status: FAILED")
        print(f"Error: {exc}")
        raise


if __name__ == "__main__":
    main()
