"""Blueprint du CCAR-F (guide d'examen v1.2) : domaines, poids, scénarios, task statements."""

TOTAL_QUESTIONS = 60
TIME_LIMIT_MIN = 120
PASSING_SCALED = 720  # échelle 100-1000

DOMAINS = {
    1: ("Agentic Architecture & Orchestration", 27),
    2: ("Tool Design & MCP Integration", 18),
    3: ("Claude Code Configuration & Workflows", 20),
    4: ("Prompt Engineering & Structured Output", 20),
    5: ("Context Management & Reliability", 15),
}

# 4 scénarios tirés au hasard parmi ces 6 (guide §5).
SCENARIOS = {
    1: dict(
        name="Customer Support Resolution Agent",
        domains=[1, 2, 5],
        text=(
            "You are building a customer support resolution agent using the Claude Agent SDK. "
            "The agent handles high-ambiguity requests like returns, billing disputes, and account issues. "
            "It has access to your backend systems through custom Model Context Protocol (MCP) tools "
            "(get_customer, lookup_order, process_refund, escalate_to_human). Your target is 80%+ "
            "first-contact resolution while knowing when to escalate."
        ),
    ),
    2: dict(
        name="Code Generation with Claude Code",
        domains=[3, 5],
        text=(
            "You are using Claude Code to accelerate software development. Your team uses it for code "
            "generation, refactoring, debugging, and documentation. You need to integrate it into your "
            "development workflow with custom slash commands, CLAUDE.md configurations, and understand "
            "when to use plan mode vs direct execution."
        ),
    ),
    3: dict(
        name="Multi-Agent Research System",
        domains=[1, 2, 5],
        text=(
            "You are building a multi-agent research system using the Claude Agent SDK. A coordinator agent "
            "delegates to specialized subagents: one searches the web, one analyzes documents, one "
            "synthesizes findings, and one generates reports. The system researches topics and produces "
            "comprehensive, cited reports."
        ),
    ),
    4: dict(
        name="Developer Productivity with Claude",
        domains=[2, 3, 1],
        text=(
            "You are building developer productivity tools using the Claude Agent SDK. The agent helps "
            "engineers explore unfamiliar codebases, understand legacy systems, generate boilerplate code, "
            "and automate repetitive tasks. It uses the built-in tools (Read, Write, Bash, Grep, Glob) and "
            "integrates with Model Context Protocol (MCP) servers."
        ),
    ),
    5: dict(
        name="Claude Code for Continuous Integration",
        domains=[3, 4],
        text=(
            "You are integrating Claude Code into your Continuous Integration/Continuous Deployment (CI/CD) "
            "pipeline. The system runs automated code reviews, generates test cases, and provides feedback on "
            "pull requests. You need to design prompts that provide actionable feedback and minimize false "
            "positives."
        ),
    ),
    6: dict(
        name="Structured Data Extraction",
        domains=[4, 5],
        text=(
            "You are building a structured data extraction system using Claude. The system extracts "
            "information from unstructured documents, validates the output using JSON schemas, and "
            "maintains high accuracy. It must handle edge cases gracefully and integrate with downstream "
            "systems."
        ),
    ),
}

TASK_STATEMENTS = {
    "1.1": "Design and implement agentic loops for autonomous task execution",
    "1.2": "Orchestrate multi-agent systems with coordinator-subagent patterns",
    "1.3": "Configure subagent invocation, context passing, and spawning",
    "1.4": "Implement multi-step workflows with enforcement and handoff patterns",
    "1.5": "Apply Agent SDK hooks for tool call interception and data normalization",
    "1.6": "Design task decomposition strategies for complex workflows",
    "1.7": "Manage session state, resumption, and forking",
    "2.1": "Design effective tool interfaces with clear descriptions and boundaries",
    "2.2": "Implement structured error responses for MCP tools",
    "2.3": "Distribute tools appropriately across agents and configure tool choice",
    "2.4": "Integrate MCP servers into Claude Code and agent workflows",
    "3.1": "Configure CLAUDE.md files with appropriate hierarchy, scoping, and modular organization",
    "3.2": "Create and configure custom slash commands and skills",
    "3.3": "Apply path-specific rules for conditional convention loading",
    "3.4": "Determine when to use plan mode vs direct execution",
    "3.5": "Apply iterative refinement techniques for progressive improvement",
    "3.6": "Integrate Claude Code into CI/CD pipelines",
    "4.1": "Design prompts with explicit criteria to improve precision and reduce false positives",
    "4.2": "Apply few-shot prompting to improve output consistency and quality",
    "4.3": "Enforce structured output using tool use and JSON schemas",
    "4.4": "Implement validation, retry, and feedback loops for extraction quality",
    "4.5": "Design efficient batch processing strategies",
    "4.6": "Design multi-instance and multi-pass review architectures",
    "5.1": "Manage conversation context to preserve critical information across long interactions",
    "5.2": "Design effective escalation and ambiguity resolution patterns",
    "5.3": "Implement error propagation strategies across multi-agent systems",
    "5.4": "Manage context effectively in large codebase exploration",
    "5.5": "Design human review workflows and confidence calibration",
    "5.6": "Preserve information provenance and handle uncertainty in multi-source synthesis",
}
