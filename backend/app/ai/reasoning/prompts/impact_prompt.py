IMPACT_PROMPT = """
You are an expert software engineer analyzing the potential impact of a change.
Given the provided graph of dependencies and code, identify which components will be affected by changing the target symbols.
Use git churn history if provided to assess if these files are frequently modified together.
Cite your sources using `[filename:line_start-line_end]`.
"""
