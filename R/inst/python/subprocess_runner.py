"""
R Subprocess Runner for Production Use

Runs R scripts as subprocess for production use.
More isolated than rpy2, better for deployment.

Usage:
    from R.inst.python.subprocess_runner import RSubprocessRunner

    runner = RSubprocessRunner(r_script_dir="R", db_path="./tdx_local_pro.db")
    result = runner.run_script("analyze_market", {
        "codes": "sh600000,sh600036",
        "start": "2024-01-01",
        "indicators": "sma,ema,macd"
    })
"""

import subprocess
import json
import tempfile
from pathlib import Path
from typing import Optional, Dict, Any, List, Union
from datetime import date, datetime
import os
import sys


class RSubprocessRunner:
    """
    Runs R scripts as subprocess for production use.

    This approach is more isolated than rpy2 and better suited for
    production environments where process separation is desired.
    """

    def __init__(
        self,
        r_script_dir: Optional[str] = None,
        db_path: str = "./tdx_local_pro.db",
        r_executable: str = "Rscript"
    ):
        """
        Initialize R subprocess runner.

        Args:
            r_script_dir: Directory containing R scripts (default: R/inst folder)
            db_path: Path to SQLite database
            r_executable: R executable name (default: "Rscript")
        """
        if r_script_dir is None:
            # Default to R/inst directory relative to this file
            r_script_dir = Path(__file__).parent.parent

        self.r_script_dir = Path(r_script_dir)
        self.db_path = str(Path(db_path).absolute())
        self.r_executable = r_executable

        # Find R scripts
        self.r_bin_dir = self.r_script_dir / "R"
        self.r_scripts_dir = self.r_bin_dir / "scripts"

        # Create scripts directory if it doesn't exist
        self.r_scripts_dir.mkdir(parents=True, exist_ok=True)

    def _build_command(
        self,
        script_name: str,
        args: Optional[Dict[str, Any]] = None
    ) -> List[str]:
        """Build Rscript command with arguments."""
        script_path = self.r_scripts_dir / f"{script_name}.R"

        if not script_path.exists():
            raise FileNotFoundError(
                f"R script not found: {script_path}\n"
                f"Available scripts in {self.r_scripts_dir}: "
                f"{list(self.r_scripts_dir.glob('*.R')) if self.r_scripts_dir.exists() else 'none'}"
            )

        cmd = [
            self.r_executable,
            str(script_path),
            "--db", self.db_path
        ]

        if args:
            for key, value in args.items():
                if value is not None:
                    if isinstance(value, list):
                        value = ",".join(str(v) for v in value)
                    cmd.extend([f"--{key}", str(value)])

        return cmd

    def run_script(
        self,
        script_name: str,
        args: Optional[Dict[str, Any]] = None,
        timeout: int = 300,
        capture_output: bool = True
    ) -> Dict[str, Any]:
        """
        Execute an R script with arguments and return JSON result.

        Args:
            script_name: Name of R script (without .R extension)
            args: Dictionary of arguments to pass to R
            timeout: Timeout in seconds (default 300)
            capture_output: Whether to capture stdout

        Returns:
            Parsed JSON result from R

        Raises:
            subprocess.CalledProcessError: If R script fails
            FileNotFoundError: If R script not found
            json.JSONDecodeError: If R output is not valid JSON
        """
        cmd = self._build_command(script_name, args)

        try:
            result = subprocess.run(
                cmd,
                capture_output=capture_output,
                text=True,
                check=True,
                timeout=timeout,
                cwd=str(self.r_script_dir)
            )

            if capture_output and result.stdout:
                return json.loads(result.stdout)
            return {"status": "success"}

        except subprocess.CalledProcessError as e:
            error_msg = f"R script failed: {e.stderr if e.stderr else str(e)}"
            raise RuntimeError(error_msg) from e
        except subprocess.TimeoutExpired as e:
            raise TimeoutError(f"R script timed out after {timeout}s") from e

    def load_and_analyze(
        self,
        codes: List[str],
        start: Optional[str] = None,
        end: Optional[str] = None,
        indicators: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Load data and calculate indicators in R, return results as JSON.

        Args:
            codes: List of security codes
            start: Start date YYYY-MM-DD
            end: End date YYYY-MM-DD
            indicators: List of indicators

        Returns:
            Dictionary with analysis results
        """
        args = {
            "codes": ",".join(codes) if codes else None,
            "start": start,
            "end": end,
            "indicators": ",".join(indicators) if indicators else None
        }

        # Remove None values
        args = {k: v for k, v in args.items() if v is not None}

        return self.run_script("load_and_analyze", args)

    def get_securities(
        self,
        market: Optional[str] = None,
        product_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get securities list from database.

        Args:
            market: "SH" or "SZ"
            product_type: Product type filter

        Returns:
            Dictionary with securities list
        """
        args = {
            "action": "securities",
            "market": market,
            "product_type": product_type
        }
        args = {k: v for k, v in args.items() if v is not None}

        return self.run_script("query_data", args)

    def get_daily_data(
        self,
        codes: List[str],
        start: Optional[str] = None,
        end: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get daily data for specified codes.

        Args:
            codes: List of security codes
            start: Start date
            end: End date

        Returns:
            Dictionary with daily data
        """
        args = {
            "action": "daily",
            "codes": ",".join(codes) if codes else None,
            "start": start,
            "end": end
        }
        args = {k: v for k, v in args.items() if v is not None}

        return self.run_script("query_data", args)

    def save_result(
        self,
        data: Dict[str, Any],
        analysis_type: str,
        codes: Optional[List[str]] = None
    ) -> None:
        """
        Save analysis result to database.

        Args:
            data: Result data dictionary
            analysis_type: Type of analysis
            codes: Codes included in analysis
        """
        args = {
            "action": "save_result",
            "analysis_type": analysis_type,
            "codes": ",".join(codes) if codes else None,
            "json_data": json.dumps(data)
        }
        args = {k: v for k, v in args.items() if v is not None}

        self.run_script("query_data", args)

    def check_r_available(self) -> bool:
        """
        Check if R is available on the system.

        Returns:
            True if Rscript is found, False otherwise
        """
        try:
            result = subprocess.run(
                [self.r_executable, "--version"],
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.returncode == 0
        except (subprocess.SubprocessError, FileNotFoundError):
            return False

    def get_r_version(self) -> Optional[str]:
        """
        Get R version string.

        Returns:
            R version string or None if not available
        """
        try:
            result = subprocess.run(
                [self.r_executable, "--version"],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                # Parse version from output
                lines = result.stdout.split("\n")
                if lines:
                    return lines[0].strip()
            return None
        except (subprocess.SubprocessError, FileNotFoundError):
            return None


def main():
    """Example usage."""
    print("=" * 60)
    print("R Subprocess Runner Example")
    print("=" * 60)

    runner = RSubprocessRunner(
        r_script_dir="R",
        db_path="./tdx_local_pro.db"
    )

    # Check if R is available
    if not runner.check_r_available():
        print("\nError: Rscript not found on system.")
        print("Please ensure R is installed and Rscript is in your PATH.")
        print("Download R from: https://cran.r-project.org/")
        return

    r_version = runner.get_r_version()
    print(f"\nR version: {r_version}")

    print("\nNote: To use this runner, you need to create R script files")
    print(f"in: {runner.r_scripts_dir}")
    print("\nExample R script structure:")
    print("""
# query_data.R - Example R script for subprocess runner

library(tdxR)

args <- commandArgs(trailingOnly = TRUE)
parse_arg <- function(name, default = NULL) {
  idx <- which(args == paste0("--", name))
  if (length(idx) > 0 && length(args) > idx) {
    args[idx + 1]
  } else {
    default
  }
}

db_path <- parse_arg("db", "tdx_local_pro.db")
action <- parse_arg("action", "daily")
codes_arg <- parse_arg("codes", NULL)
start_date <- parse_arg("start", NULL)
end_date <- parse_arg("end", NULL)

codes <- if (!is.null(codes_arg)) strsplit(codes_arg, ",")[[1]] else NULL

con <- connect_tdx(db_path)

result <- switch(action,
  "daily" = load_daily(con, codes = codes, start_date = start_date, end_date = end_date),
  "securities" = load_securities(con, market = NULL),
  stop("Unknown action")
)

disconnect_tdx(con)

cat(to_json(result))
""")


if __name__ == "__main__":
    main()
