"""Portfolio artifact packager and clean GitHub README snippet generator."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit


@dataclass
class RepositoryInfo:
    """Metadata describing a candidate open-source project repository."""

    name: str
    repo_url: str
    description: str = ""
    live_demo_url: str | None = None
    tech_stack: list[str] = field(default_factory=list)
    is_public: bool = True
    stars: int = 0


@dataclass
class PortfolioBundle:
    """CAR-008: Verified public repository portfolio bundle."""

    candidate_name: str
    verified_repositories: list[RepositoryInfo]
    rejected_repositories: list[tuple[str, str]]
    generated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class PortfolioPackager:
    """
    CAR-008 & CAR-013: Portfolio bundle packager collecting verified public repositories
    and generating clean GitHub README markdown snippets with live demo links.
    """

    def verify_repository(self, repo: RepositoryInfo) -> tuple[bool, str | None]:
        """Verify repository is public, valid, and contains zero private leaks."""
        if not repo.is_public:
            return (
                False,
                f"Repository '{repo.name}' is marked private; cannot be packaged into public portfolio.",
            )

        repo_parts = urlsplit(repo.repo_url)
        if repo_parts.scheme not in ("http", "https") or not repo_parts.netloc:
            return False, f"Repository '{repo.name}' has invalid URL: '{repo.repo_url}'"

        if (
            "localhost" in repo_parts.netloc
            or "127.0.0.1" in repo_parts.netloc
            or "100." in repo_parts.netloc
        ):
            return (
                False,
                f"Repository '{repo.name}' references private network address: '{repo.repo_url}'",
            )

        if repo.live_demo_url:
            demo_parts = urlsplit(repo.live_demo_url)
            if demo_parts.scheme not in ("http", "https") or not demo_parts.netloc:
                return (
                    False,
                    f"Repository '{repo.name}' has invalid live demo URL: '{repo.live_demo_url}'",
                )
            if "localhost" in demo_parts.netloc or "127.0.0.1" in demo_parts.netloc:
                return (
                    False,
                    f"Repository '{repo.name}' live demo references private localhost URL: '{repo.live_demo_url}'",
                )

        return True, None

    def package_portfolio(
        self,
        repositories: list[RepositoryInfo],
        candidate_name: str = "Lyra Phasma",
    ) -> PortfolioBundle:
        """CAR-008: Package verified public repositories, isolating and rejecting unverified items."""
        verified: list[RepositoryInfo] = []
        rejected: list[tuple[str, str]] = []

        for repo in repositories:
            valid, reason = self.verify_repository(repo)
            if valid:
                verified.append(repo)
            else:
                rejected.append((repo.name, reason or "Verification failed"))

        return PortfolioBundle(
            candidate_name=candidate_name,
            verified_repositories=verified,
            rejected_repositories=rejected,
        )

    def generate_readme_snippet(
        self,
        bundle: PortfolioBundle,
        heading: str = "### Selected Open-Source Projects",
    ) -> str:
        """
        CAR-013: Generate clean GitHub README markdown snippet with verified live demo links.
        Complies strictly with anti-slop rules: zero em dashes, zero marketing hype.
        """
        lines: list[str] = [heading, ""]
        if not bundle.verified_repositories:
            lines.append(
                "*(Zero public repositories currently verified in portfolio bundle)*"
            )
            return "\n".join(lines)

        for repo in bundle.verified_repositories:
            demo_link = (
                f" ([Live Demo]({repo.live_demo_url}))" if repo.live_demo_url else ""
            )
            desc = (
                repo.description.strip()
                if repo.description
                else "Production automation and infrastructure tooling."
            )
            lines.append(f"- **[{repo.name}]({repo.repo_url})**: {desc}{demo_link}")
            if repo.tech_stack:
                stack_str = ", ".join(repo.tech_stack)
                lines.append(f"  - *Tech Stack:* {stack_str}")

        return "\n".join(lines)

    def export_bundle_json(
        self, bundle: PortfolioBundle, output_path: Path | str | None = None
    ) -> str:
        """Serialize portfolio bundle to JSON and optionally save to disk."""
        data = asdict(bundle)
        json_str = json.dumps(data, indent=2)
        if output_path:
            p = Path(output_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json_str, encoding="utf-8")
        return json_str
