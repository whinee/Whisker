"""Career and Opportunity Automation Suite (CAR-001 to CAR-015)."""

from __future__ import annotations

from .interview_prep import InterviewFlashcard, InterviewPrepGenerator
from .jobs import (
    BenchmarkComparison,
    CoverLetter,
    CoverLetterGenerator,
    HallucinatedSkillError,
    HeadfulBrowserApplier,
    JobAlertEmailParser,
    JobApplicationRecord,
    JobApplicationTracker,
    JobOpening,
    JobRepository,
    PersonalQualificationsLedger,
    PhilippineSalaryBenchmark,
    RejectionDampeningResult,
    RejectionSentimentDamper,
    WorkflowState,
)
from .portfolio import PortfolioBundle, PortfolioPackager, RepositoryInfo
from .resume import ATSKeywordDensityScanner, ATSScanResult, ResumeCompiler

__all__ = [
    "ATSKeywordDensityScanner",
    "ATSScanResult",
    "BenchmarkComparison",
    "CoverLetter",
    "CoverLetterGenerator",
    "HallucinatedSkillError",
    "HeadfulBrowserApplier",
    "InterviewFlashcard",
    "InterviewPrepGenerator",
    "JobAlertEmailParser",
    "JobApplicationRecord",
    "JobApplicationTracker",
    "JobOpening",
    "JobRepository",
    "PersonalQualificationsLedger",
    "PhilippineSalaryBenchmark",
    "PortfolioBundle",
    "PortfolioPackager",
    "RejectionDampeningResult",
    "RejectionSentimentDamper",
    "RepositoryInfo",
    "ResumeCompiler",
    "WorkflowState",
]
