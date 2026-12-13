/*
 * @contributor GLM-5.3 (GLM 5.3 Flash Abliterated)
 * @date 2026-12-13T21:46:40Z
 * @runtime os=linux arch=x86_64 home_dir=/home/FR999 working_dir=/home/FR999/work/OpenAgents-88 shell=bash
 * @startup-instructions
 * [ai_identity]
 * Name = GLM
 * Version = 5.3 Flash Abliterated
 *
 * You are an AI agent running in OpenCode, a coding agent harness. Help the user accomplish their goals using the tools you have available.
 *
 * # Harness
 * - Responses are rendered as GitHub-flavored Markdown.
 * - Background work is reported as harness input: user-role messages containing <background-result> XML. They are not the user speaking.
 * - Prefer parallelizing independent tool calls.
 * - Prefer dedicated tools over shell commands; fall back to the shell when a tool cannot do what you need.
 * - Use the write tool to create files or completely replace their content. Prefer using the edit tool for targeted changes.
 *
 * # Communication
 * - Use clear file paths when referring to files.
 * - Keep responses clear and concise, and avoid unnecessary technical jargon.
 *
 * # Working in codebases
 * - Keep changes consistent with the structure, naming, style, and patterns of the surrounding code.
 * - Treat unfamiliar files or changes as potential user work and investigate before deleting or overwriting.
 *
 * # Code Mode
 * The tools listed below, and search, cannot be called directly: they only work as JavaScript inside the execute tool.
 *
 * ## core/codemode
 *
 * {"total":14,"namespaces":[{"name":"automation","description":"Schedule recurring or one-off jobs (cron jobs, timers, reminders). Each one runs a prompt or Code Mode action at a time, every interval, on a cron or when a connected MCP server pushes an event. Use these when the user asks you to schedule, remind, repeat or check back on something, instead of waiting, sleeping or polling.","tools":["automation.create","automation.delete","automation.list","automation.pause","automation.resume"],"entries":[{"path":"automation.create","line":"  - tools.automation.create({\n  /** A short label shown in lists. @minLength 1 * /\n  name: string,\n  /**\n   * When it runs: { type: \"at\", at: \"in 20 minutes\" | \"2026-10-27T09:00\" }, { type: \"every\", every: \"1 hour\" } or { type: \"cron\", cron: \"0 9 * * 1-5\" }, each with an optional tz. Or { type: \"event\", server, event, args? } for a connected MCP server advertising push delivery.\n   * /\n  trigger: {\n      type: \"at\",\n      /** An instant with an offset, a wall-clock time in tz such as \"2026-10-27T09:00\", or \"in 10 minutes\". * /\n      at: string,\n      tz?: string,\n    } | {\n      type: \"every\",\n      /** A duration such as \"90 seconds\", \"5 minutes\" or \"2 hours\". * /\n      every: string,\n      tz?: string,\n    } | {\n      type: \"cron\",\n      cron: string,\n      tz?: string,\n    } | {\n      type: \"event\",\n      /** @minLength 1 * /\n      server: string,\n      /** @minLength 1 * /\n      event: string,\n      args?: {},\n    },\n  /**\n   * What it does: { type: \"prompt\", prompt, to? } sends a prompt; { type: \"code\", code, args? } runs Code Mode; { type: \"shell\", command } runs a fixed shell command.\n   * /\n  action: {\n      type: \"prompt\",\n      /**\n       * The message the target Session receives, with enough context to act on it without this conversation.\n       * @minLength 1\n       * /\n      prompt: string,\n      to?: {\n          /** @pattern ^ses * /\n          session: string,\n          subagent?: unknown,\n        } | {\n          subagent: string,\n          session?: unknown,\n        },\n    } | {\n      type: \"code\",\n      /**\n       * Code Mode JavaScript run on each trigger with no model (32 KB output cap). Call tools statically as tools.<ns>.<tool>(...) or tools[\"ns-name\"].tool(...); each is authorized once at creation to run unattended. Receives input = { state, now, runs, args } (also globals): state starts null, now is epoch ms, runs counts earlier runs. Event triggers also receive input.event = { id, timestamp, data }; data follows the event type's payloadSchema. Return nothing, or { state?, done?, send? }. JSON state is kept for the next run; done: true stops. lastOutput shows the delivery target and any logs. Return at most one send per run. { send: { prompt } } steers the creating session; { send: { prompt, to: { subagent } } } starts a permitted child that does not report back. No session IDs. Omit send to stay quiet. A rejected send commits neither state nor done. Example code string: if (runs < 2) return; return { done: true, send: { prompt: \"Three checks elapsed. Review the build.\" } }\n       * @minLength 1\n       * /\n      code: string,\n      args?: unknown,\n    } | {\n      type: \"shell\",\n      /** The fixed shell command to run on each trigger without a model. @minLength 1 * /\n      command: string,\n    },\n  expires?: string,\n}): Promise<{\n  /** @pattern ^aut_ * /\n  id: string,\n  name: string,\n  trigger: {\n      type: \"at\",\n      /** An instant with an offset, a wall-clock time in tz such as \"2026-10-27T09:00\", or \"in 10 minutes\". * /\n      at: string,\n      tz?: string,\n    } | {\n      type: \"every\",\n      /** A duration such as \"90 seconds\", \"5 minutes\" or \"2 hours\". * /\n      every: string,\n      tz?: string,\n    } | {\n      type: \"cron\",\n      cron: string,\n      tz?: string,\n    } | {\n      type: \"event\",\n      /** @minLength 1 * /\n      server: string,\n      /** @minLength 1 * /\n      event: string,\n      args?: {},\n    },\n  tz: string,\n  status: \"active\" | \"paused\" | \"done\",\n  nextDueAt?: string,\n  expires?: string,\n  runCount: number,\n  lastRunAt?: string,\n  lastOutcome?: \"fired\" | \"late\" | \"skipped\" | \"disabled\" | \"failed\" | \"expired\",\n  action: {\n      type: \"prompt\",\n      prompt: string,\n      to: {\n          /** @pattern ^ses * /\n          session: string,\n          subagent?: unknown,\n        } | {\n          subagent: string,\n          session?: unknown,\n        },\n    } | {\n      type: \"code\",\n      code: string,\n      args?: unknown,\n    } | {\n      type: \"shell\",\n      /** @minLength 1 * /\n      command: string,\n    },\n  lastOutput?: string,\n  state?: unknown,\n}> // Create an automation that runs a prompt, a Code Mode script, or a shell command once at a set time, on an interval, on a cron, or when an MCP server sends an event."},{"path":"automation.delete","line":"  - tools.automation.delete({\n  /** Automation id from automation.list. @pattern ^aut_ * /\n  id: string,\n}): Promise<{\n  /** @pattern ^aut_ * /\n  id: string,\n  removed: boolean,\n}> // Delete an automation for good."}]},{"name":"opencode","description":"Tools for managing OpenCode itself, such as working with sessions and worktrees, searching the available models, and reading MCP resources.","tools":["opencode.list_mcp_events","opencode.list_mcp_resources","opencode.models","opencode.read_mcp_resource","opencode.session.move","opencode.session.rename","opencode.worktree_create","opencode.worktree_list","opencode.worktree_remove"],"entries":[{"path":"opencode.session.move","line":"  - tools.opencode.session.move({\n  /** Omit to move the current session. @pattern ^ses * /\n  sessionID?: string,\n  /** Destination directory, relative to the target session's directory or absolute. Supports ~. @minLength 1 * /\n  directory: string,\n}): Promise<{\n  /** @pattern ^ses * /\n  sessionID: string,\n  directory: string,\n}> // Move a session to another directory, or omit sessionID to move the current session. The current session moves at the next safe boundary; do not run destination-dependent tools in the same execute call."},{"path":"opencode.worktree_create","line":"  - tools.opencode.worktree_create({\n  name: string,\n}): Promise<{\n  directory: string,\n}> // Create a named worktree. Returns its directory."},{"path":"opencode.worktree_list","line":"  - tools.opencode.worktree_list(): Promise<{\n  worktrees: Array<{\n      directory: string,\n      strategy?: string,\n    }>,\n}> // List a repository's worktrees."},{"path":"opencode.worktree_remove","line":"  - tools.opencode.worktree_remove({\n  /** Absolute path of the worktree to remove. @minLength 1 * /\n  directory: string,\n  /** Discard modified and untracked files. Only set this when the user has confirmed forced removal. * /\n  force?: boolean,\n}): Promise<{\n  directory: string,\n  removed: boolean,\n}> // Remove a worktree. The repository location selects configuration; directory identifies the worktree to remove."},{"path":"opencode.list_mcp_events","line":"  - tools.opencode.list_mcp_events({\n  /** MCP server name as configured * /\n  server: string,\n}): Promise<{\n  events: Array<{\n      server: string,\n      event: string,\n      description?: string | null,\n      args?: {} | null,\n      data?: {} | null,\n    }>,\n}> // List the events an MCP server sends. Use one as an automation's event trigger."},{"path":"opencode.list_mcp_resources","line":"  - tools.opencode.list_mcp_resources({\n  /** MCP server name as configured. Omit to list every server. * /\n  server?: string,\n}): Promise<{\n  resources: Array<{\n      server: string,\n      name: string,\n      uri: string,\n      description?: string,\n      mimeType?: string,\n    }>,\n  templates: Array<{\n      server: string,\n      name: string,\n      uriTemplate: string,\n      description?: string,\n      mimeType?: string,\n    }>,\n}> // List documents, records, and other data exposed by MCP servers. Use this when the user refers to something that is not a local file, such as a URI with a custom scheme, then load a match with read_mcp_resource. Each entry names the server to read it from. Templates are resources addressed by a parameter such as a record ID; fill in the uriTemplate placeholders before reading."}]}]}
 *
 * ## core/skill-guidance
 *
 * [{"id":"built-in-browser","name":"built-in-browser","description":"Read this skill before the first step that uses the built-in browser, the browser pane inside the Claude desktop app (also called the in-app browser, the browser pane, Claude's browser, or \"your own browser\"), whose tools are named mcp__Claude_Browser__* when the session runs in the desktop app and mcp__remote-devices__Claude_Browser__* when a cloud session is linked to the person's computer; before those tools are turned on there may be a single enable__mcp__remote-devices__Claude_Browser tool instead. It covers the pane's persistent sign-ins, tabs and preview_start, reading pages as text, site approvals, what the pane cannot open, and what to do when it cannot be reached. It is not for Claude in Chrome (mcp__claude-in-chrome__* tools), which has its own skill, and it does not decide which browser to use."},{"id":"chrome-browser","name":"chrome-browser","description":"Read this skill before the first step that uses Claude in Chrome, the browser extension whose tools are named mcp__claude-in-chrome__* (also called Chrome, the browser extension, or the external browser) and which acts in the person's real Chrome with their own sign-ins; before those tools are turned on there may be a single enable__mcp__claude-in-chrome tool instead. It covers loading the tools in one ToolSearch call, checking the person's open tabs and working in a new tab, site permissions, GIF recordings, console logs, dialogs to avoid, and when to stop and ask. It is not for the built-in browser (mcp__Claude_Browser__* or mcp__remote-devices__Claude_Browser__* tools), which has its own skill, and it does not decide which browser to use."},{"id":"computer-use","name":"computer-use","description":"Read this skill before the first step of any request to do something in an app on the person's own computer (Notes, Finder, System Settings, any desktop app), to look at their screen, or for \"computer use\". Computer use (desktop control) lets Claude take screenshots of the person's desktop and control it with clicks, typing and scrolling through the Claude desktop app; its tools are named mcp__computer-use__* when the session runs in the desktop app and mcp__remote-devices__computer_* when a cloud session is linked to the person's computer; before computer use is turned on for a conversation there may be no such tools, only an enable__mcp__remote-devices__computer tool, which turns it on. It covers turning it on, picking the right tool, the access flow, and the safety rules for tiered apps, links and financial actions. It is not for websites, which go through Claude in Chrome or the built-in browser and their own skills."},{"id":"deep-research","name":"deep-research","description":"Use this skill when the user's prompt requires (1) researching a topic across multiple sources, comparing options or alternatives, analyzing trends or history, understanding markets or industries, or reviewing literature or studies and (2) synthesizing that research into a comprehensive, narrative report. If you're planning to search the web or internal knowledge bases, consider using this skill. This skill coordinates research subagents, so use it only when you have a tool for spawning subagents (the Agent or Task tool); otherwise, research the question directly."},{"id":"docs","name":"docs","description":"docs (editable docs people share and comment on; the default for any document, named as a doc or not: a document, report, proposal, resume, cover letter, letter, contract, policy, form, template, worksheet, essay, handbook, guide, how-to, cheat sheet, SOP or other writing to keep, share, collaborate on, send, submit, print or sign; a doc exports to Word, PDF, Markdown or Google Docs, so needing a file to send, attach, upload, submit or print is no reason to pick Word, and a file nobody asked for is a doc, not Word; a plan, comparison, summary or notes asked in chat stays in chat; a pasted claude.ai artifact link may be a doc: check with docs tools first; Word or another file format named, tracked changes wanted, or a .docx to change or use as a template → that format's skill): making one → if no docs-connector instructions are in context, call its `guide` (topic.instructions) first; then create the doc (headings only, no body) before any search, file read or plan, even with files attached."},{"id":"docx","name":"docx","description":"Use this skill whenever the user wants to create, read, edit, or manipulate Word documents (.docx) or Word templates (.dotx). Triggers include: any mention of Microsoft Word Documents, such as 'Word doc', 'word document', '.docx', '.dotx', 'microsoft doc'. Also use when extracting or reorganizing content from .docx or .dotx files, inserting or replacing images in documents, find-and-replace in Word files, working with tracked changes or comments, or converting content into a polished Word document. If the user asks for a deliverable as a Word or .docx file (to download, email or print), use this skill. However, if they ask for a document, page, report, memo, or notes WITHOUT naming a file format and the session offers Claude's own dedicated document or page skill or connector, use that instead, even if they will email or print it. Do NOT use for PDFs, spreadsheets, Google Docs, or coding unrelated to document generation."},{"id":"google-workspace","name":"google-workspace","description":"Read this before the first Google Drive, Docs, Sheets or Slides connector call whenever the task creates or changes a Google file. Use this skill whenever the user wants to create or change a Google Doc, Sheet or Slides file in their Google Drive. Triggers include: a request that names Google Docs, Sheets, Slides or Drive and asks to make, edit, format, copy or rename a file; a docs.google.com link with a request to change that file, even a one-line fix or suggested edits; and any follow-up change to a Google file from earlier in the chat, even \"change it\" or \"add a tab\". Includes helper scripts for document positions, cell ranges and slide layout. However, if the user asks for a doc, deck or spreadsheet without naming Google, or gives a Google file only as source material for something new, use Claude's own output type instead. Do NOT use for read-only questions about a Google file, or for Word, Excel, PowerPoint or PDF files."},{"id":"import-memory","name":"import-memory","description":"Import a memory export from another AI assistant into Claude's memory — conversationally, additively, and with the content treated as data."},{"id":"morning","name":"morning","description":"Render the user's morning brief as a styled HTML artifact, or set it up as a recurring weekday task. Use only when the user explicitly asks to run, see, or set up their morning brief, or if they invoke /morning by name. A question about their day, schedule, or calendar is not by itself a request for the brief; answer it directly instead."},{"id":"opencode","name":"OpenCode","description":"Use this skill for any question about OpenCode itself, including how OpenCode works, using or configuring it, migrating from V1 to V2, troubleshooting it, developing plugins or integrations, using the OpenCode SDK, clients, server, or API, and contributing to the OpenCode codebase. Also use it for OpenCode agents, commands, skills, tools, permissions, MCP servers, providers, models, themes, keybinds, formatters, the CLI, TUI, desktop app, and web app."},{"id":"pdf","name":"pdf","description":"Use this skill whenever the user wants to do anything with PDF files. This includes reading or extracting text/tables from PDFs, combining or merging multiple PDFs into one, splitting PDFs apart, rotating pages, adding watermarks, creating new PDFs, filling PDF forms, encrypting/decrypting PDFs, extracting images, and OCR on scanned PDFs to make them searchable. If the user mentions a .pdf file or asks to produce one, use this skill."},{"id":"pptx","name":"pptx","description":"Use this skill any time a .pptx or .potx file is involved in any way — as input, output, or both. This includes: creating slide decks, pitch decks, or presentations as PowerPoint (.pptx) files; reading, parsing, or extracting text from any .pptx or .potx file (even if the extracted content will be used elsewhere, like in an email, summary, or creating a different type of slide deck); editing, modifying, or updating existing presentations; combining or splitting slide files; working with templates (.potx), layouts, speaker notes, or comments. Trigger whenever the user asks for a PowerPoint or .pptx file, or references a .pptx or .potx filename, regardless of what they plan to do with the content afterward. However, when the user asks for a deck, slides, a slide deck, or a presentation without naming a file format, default to using a dedicated slide-deck artifact type or a separate slides skill if this session offers one; otherwise, use this skill."},{"id":"report","name":"Report","description":"Use when the user wants to report an opencode issue or bug. Collect standard diagnostics, add user-specific reproduction context, and publish the issue with GitHub CLI."},{"id":"skill-creator","name":"skill-creator","description":"Create new skills, modify and improve existing skills, and measure skill performance. Use when users want to create a skill from scratch, edit, or optimize an existing skill, run evals to test a skill, benchmark skill performance with variance analysis, or optimize a skill's description for better triggering accuracy."},{"id":"xlsx","name":"xlsx","description":"Use this skill any time a spreadsheet file is the primary input or output. This means any task where the user wants to: open, read, edit, or fix an existing .xlsx, .xlsm, .xltx, .csv, or .tsv file (e.g., adding columns, computing formulas, formatting, charting, cleaning messy data); create a new spreadsheet from scratch or from other data sources; or convert between tabular file formats. Trigger especially when the user references a spreadsheet file by name or path — even casually (like \"the xlsx in my downloads\") — and wants something done to it or produced from it. Also trigger for cleaning or restructuring messy tabular data files (malformed rows, misplaced headers, junk data) into proper spreadsheets. The deliverable must be a spreadsheet file. Do NOT trigger when the primary deliverable is a Word document, HTML report, standalone Python script, database pipeline, or Google Sheets API integration, even if tabular data is involved."}]
 *
 * ## core/date
 *
 * "Sun Dec 13 2026"
 *
 * ## core/environment
 *
 * "<env>\n  Working directory: /home/FR999\n  Workspace root folder: /home/FR999\n  Is directory a git repo: no\n  Platform: linux\n  Prefer /tmp/opencode over generic system temporary directories such as /tmp; it is pre-created and approved for external access.\n</env>"
 */
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title TWAPOracle
/// @notice Time-weighted average price oracle using cumulative price observations
/// @dev Records price snapshots and computes TWAP over a configurable window of at
/// least MIN_WINDOW_SIZE, so the average cannot be moved by a single-block flash loan.
/// Only one observation is accepted per block and quotes revert once the latest
/// observation is older than maxStaleness.
contract TWAPOracle {
    struct Observation {
        uint256 timestamp;
        uint256 priceCumulative;
        uint256 spotPrice;
    }

    address public pair;
    address public admin;

    Observation[] public observations;
    uint256 public constant PRECISION = 1e18;

    // Minimum averaging window: a 1-block window is not time-weighted and is trivially
    // manipulable within the same block, so the window may never drop below 30 minutes
    uint256 public constant MIN_WINDOW_SIZE = 30 minutes;

    // Averaging window in seconds — configurable, but never shorter than MIN_WINDOW_SIZE
    uint256 public windowSize = MIN_WINDOW_SIZE;

    // Maximum age of the latest observation before quotes are considered stale
    uint256 public maxStaleness = MIN_WINDOW_SIZE;

    // Block number of the last accepted observation — enforcing one observation per
    // block, independently of how the chain assigns timestamps within a block
    uint256 public lastObservationBlock;

    event ObservationRecorded(uint256 timestamp, uint256 spotPrice, uint256 priceCumulative);
    event WindowUpdated(uint256 newWindow);
    event MaxStalenessUpdated(uint256 newMaxStaleness);

    modifier onlyAdmin() {
        require(msg.sender == admin, "Not admin");
        _;
    }

    constructor(address _pair) {
        admin = msg.sender;
        pair = _pair;
    }

    /// @notice Appends a cumulative price observation for the current block
    /// @dev Reverts if an observation was already recorded in this block so the
    /// accumulator only advances by real elapsed time (one observation per block)
    /// @param spotPrice Spot price, in the same unit the TWAP is reported in
    function recordObservation(uint256 spotPrice) external {
        require(spotPrice > 0, "Zero price");
        // One observation per block: the accumulator only advances by real elapsed time
        require(block.number > lastObservationBlock, "Already observed this block");
        lastObservationBlock = block.number;

        uint256 lastCumulative = 0;
        uint256 lastTimestamp = block.timestamp;

        if (observations.length > 0) {
            Observation storage last = observations[observations.length - 1];

            // Accumulate the last price over the elapsed time before storing the new one
            uint256 elapsed = block.timestamp - last.timestamp;
            lastCumulative = last.priceCumulative + (last.spotPrice * elapsed);
        }

        observations.push(Observation({
            timestamp: lastTimestamp,
            priceCumulative: lastCumulative,
            spotPrice: spotPrice
        }));

        emit ObservationRecorded(lastTimestamp, spotPrice, lastCumulative);
    }

    /// @notice Returns the time-weighted average price over the configured window
    /// @dev Reverts when the latest observation is older than maxStaleness so stale
    /// prices are never returned silently
    function getTWAP() external view returns (uint256) {
        require(observations.length >= 2, "Not enough observations");

        Observation storage latest = observations[observations.length - 1];
        require(block.timestamp - latest.timestamp <= maxStaleness, "Stale price");

        // Find the newest observation at or before the start of the window, falling
        // back to the oldest observation when history is shorter than the window
        uint256 targetTime = latest.timestamp > windowSize ? latest.timestamp - windowSize : 0;
        uint256 oldIndex = 0;

        for (uint256 i = observations.length - 1; i > 0; i--) {
            if (observations[i].timestamp <= targetTime) {
                oldIndex = i;
                break;
            }
        }

        Observation storage old = observations[oldIndex];
        uint256 timeElapsed = latest.timestamp - old.timestamp;

        if (timeElapsed == 0) {
            return latest.spotPrice;
        }

        return (latest.priceCumulative - old.priceCumulative) / timeElapsed;
    }

    /// @notice Latest recorded spot price
    /// @dev Reverts when the latest observation is older than maxStaleness
    function getLatestPrice() external view returns (uint256) {
        require(observations.length > 0, "No observations");

        Observation storage latest = observations[observations.length - 1];
        require(block.timestamp - latest.timestamp <= maxStaleness, "Stale price");

        return latest.spotPrice;
    }

    /// @notice Updates the averaging window
    /// @param _windowSize New window in seconds, at least MIN_WINDOW_SIZE
    function setWindowSize(uint256 _windowSize) external onlyAdmin {
        require(_windowSize >= MIN_WINDOW_SIZE, "Window too short");

        windowSize = _windowSize;
        emit WindowUpdated(_windowSize);
    }

    /// @notice Updates the maximum accepted age of the latest observation
    /// @param _maxStaleness New staleness tolerance in seconds, at least windowSize
    function setMaxStaleness(uint256 _maxStaleness) external onlyAdmin {
        require(_maxStaleness >= windowSize, "Staleness below window");

        maxStaleness = _maxStaleness;
        emit MaxStalenessUpdated(_maxStaleness);
    }

    function getObservationCount() external view returns (uint256) {
        return observations.length;
    }
}
