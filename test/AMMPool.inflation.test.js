/*
 * Tests for the AMMPool first-depositor inflation hardening (issue #69):
 *  - the first deposit locks MINIMUM_LIQUIDITY (1000) shares to address(0) forever
 *  - removeLiquidity is priced from the internal reserves, never from balances
 *  - donations do not move pricing until sync() folds them into the reserves
 *  - the classic inflation attack is reproduced atomically and fails to drain the
 *    next depositor
 */
/**
 * @contributor GLM-5.3 (GLM 5.3 Flash Abliterated)
 * @date 2026-12-13T21:49:14Z
 * @runtime os=linux arch=x86_64 home_dir=/home/FR999 working_dir=/home/FR999/work/OpenAgents-69 shell=bash
 * @startup-instructions The complete raw startup text loaded before any user messages, verbatim:
 *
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

const { expect } = require("chai");
const { ethers } = require("hardhat");

const MINIMUM_LIQUIDITY = 1000n;
const MIN_INITIAL = 1001n; // smallest first deposit that clears MINIMUM_LIQUIDITY
const E18 = 10n ** 18n;
const FUND = 10n ** 27n;

describe("AMMPool inflation-attack hardening", function () {
  let pool, tokenA, tokenB, attackerContract;
  let deployer, attacker, victim, lp1, lp2;
  let poolAddress, tokenAAddress, tokenBAddress;

  beforeEach(async function () {
    [deployer, attacker, victim, lp1, lp2] = await ethers.getSigners();

    const Token = await ethers.getContractFactory("PoolTestToken");
    tokenA = await Token.deploy("Token A", "A");
    await tokenA.waitForDeployment();
    tokenB = await Token.deploy("Token B", "B");
    await tokenB.waitForDeployment();

    const Pool = await ethers.getContractFactory("AMMPool");
    pool = await Pool.deploy(await tokenA.getAddress(), await tokenB.getAddress());
    await pool.waitForDeployment();

    poolAddress = await pool.getAddress();
    tokenAAddress = await tokenA.getAddress();
    tokenBAddress = await tokenB.getAddress();

    const Attacker = await ethers.getContractFactory("InflationAttacker");
    attackerContract = await Attacker.deploy(poolAddress, tokenAAddress, tokenBAddress);
    await attackerContract.waitForDeployment();

    // Everyone (including the attacker contract) starts funded and pre-approved.
    for (const signer of [attacker, victim, lp1, lp2, deployer]) {
      await tokenA.mint(signer.address, FUND);
      await tokenB.mint(signer.address, FUND);
      await tokenA.connect(signer).approve(poolAddress, ethers.MaxUint256);
      await tokenB.connect(signer).approve(poolAddress, ethers.MaxUint256);
    }
    await tokenA.mint(await attackerContract.getAddress(), FUND);
    await tokenB.mint(await attackerContract.getAddress(), FUND);
  });

  async function balancesOf(address) {
    return [await tokenA.balanceOf(address), await tokenB.balanceOf(address)];
  }

  async function reservesOf() {
    const [reserveA, reserveB] = await pool.getReserves();
    return [reserveA, reserveB];
  }

  describe("minimum liquidity lock", function () {
    it("locks MINIMUM_LIQUIDITY LP tokens to address(0) on the first deposit", async function () {
      await pool.connect(lp1).addLiquidity(2000n, 2000n);

      expect(await pool.MINIMUM_LIQUIDITY()).to.equal(MINIMUM_LIQUIDITY);
      // sqrt(2000 * 2000) == 2000 shares: 1000 locked to address(0), 1000 to the LP
      expect(await pool.liquidity(ethers.ZeroAddress)).to.equal(MINIMUM_LIQUIDITY);
      expect(await pool.liquidity(lp1.address)).to.equal(1000n);
      expect(await pool.totalLiquidity()).to.equal(2000n);
    });

    it("reverts when the first deposit cannot cover MINIMUM_LIQUIDITY", async function () {
      await expect(pool.connect(lp1).addLiquidity(1000n, 1000n)).to.be.revertedWith(
        "Insufficient initial liquidity"
      );
      await expect(pool.connect(lp1).addLiquidity(1n, 1n)).to.be.revertedWith(
        "Insufficient initial liquidity"
      );
      expect(await pool.totalLiquidity()).to.equal(0n);
    });

    it("keeps the minimum locked forever after the first depositor exits", async function () {
      const [startA, startB] = await balancesOf(lp1.address);

      await pool.connect(lp1).addLiquidity(2000n, 2000n);
      await pool.connect(lp1).removeLiquidity(1000n);

      const [endA, endB] = await balancesOf(lp1.address);
      expect(startA - endA).to.equal(1000n);
      expect(startB - endB).to.equal(1000n);

      expect(await pool.liquidity(lp1.address)).to.equal(0n);
      expect(await pool.totalLiquidity()).to.equal(MINIMUM_LIQUIDITY);
      const [reserveA, reserveB] = await reservesOf();
      expect(reserveA).to.equal(1000n);
      expect(reserveB).to.equal(1000n);

      // address(0) holds the locked shares and can never burn them
      expect(await pool.liquidity(ethers.ZeroAddress)).to.equal(MINIMUM_LIQUIDITY);
      await expect(pool.removeLiquidity(1n)).to.be.revertedWith("Invalid amount");
    });
  });

  describe("removeLiquidity uses internal reserves", function () {
    it("prices the withdrawal from reserves, not from the contract's balances", async function () {
      await pool.connect(lp1).addLiquidity(2000n, 2000n);
      await pool.connect(lp2).addLiquidity(2000n, 2000n); // reserves 4000/4000, supply 4000

      // Donate without syncing: the balances (104000) now exceed the reserves (4000).
      await tokenA.connect(victim).transfer(poolAddress, 100000n);
      await tokenB.connect(victim).transfer(poolAddress, 100000n);

      // 1000 of 4000 shares against 4000 reserves => 1000 per token, not the
      // 26000 per token a balance-based payout would produce.
      const [startA, startB] = await balancesOf(lp1.address);
      await pool.connect(lp1).removeLiquidity(1000n);
      const [endA, endB] = await balancesOf(lp1.address);

      expect(endA - startA).to.equal(1000n);
      expect(endB - startB).to.equal(1000n);

      const [reserveA, reserveB] = await reservesOf();
      expect(reserveA).to.equal(3000n);
      expect(reserveB).to.equal(3000n);
      // The unsynced donation is still sitting in the pool, untouched.
      expect(await tokenA.balanceOf(poolAddress)).to.equal(3000n + 100000n);
    });
  });

  describe("donation handling", function () {
    it("ignores donations for pricing until sync() folds them in", async function () {
      await pool.connect(lp1).addLiquidity(10000n, 10000n);

      const quoteBefore = await pool.connect(victim).swap.staticCall(tokenAAddress, 1000n, 0);

      await tokenA.connect(victim).transfer(poolAddress, 1000000n);

      // A raw transfer changes no pricing input.
      const [reserveA] = await reservesOf();
      expect(reserveA).to.equal(10000n);
      const quoteAfterDonation = await pool.connect(victim).swap.staticCall(tokenAAddress, 1000n, 0);
      expect(quoteAfterDonation).to.equal(quoteBefore);

      // sync() is permissionless and adopts the donation.
      await pool.connect(victim).sync();
      const [syncedA] = await reservesOf();
      expect(syncedA).to.equal(1010000n);

      const quoteAfterSync = await pool.connect(victim).swap.staticCall(tokenAAddress, 1000n, 0);
      expect(quoteAfterSync).to.be.lessThan(quoteBefore);
    });

    it("honours a donation when the next depositor mints shares", async function () {
      await pool.connect(lp1).addLiquidity(2000n, 2000n);

      await tokenA.connect(victim).transfer(poolAddress, 1000000n);
      await tokenB.connect(victim).transfer(poolAddress, 1000000n);

      // No explicit sync: addLiquidity syncs internally, so the deposit is priced
      // against the donated reserves (1002000) and 2000/2000 only mints 3 shares.
      await pool.connect(lp2).addLiquidity(2000n, 2000n);

      expect(await pool.liquidity(lp2.address)).to.equal(3n);
      const [reserveA, reserveB] = await reservesOf();
      expect(reserveA).to.equal(1004000n);
      expect(reserveB).to.equal(1004000n);
    });
  });

  describe("first-depositor inflation attack", function () {
    it("defeats the attack: the victim keeps almost all of their deposit", async function () {
      const donation = E18;
      const victimDeposit = E18;
      const attackerAddress = await attackerContract.getAddress();
      const funded = await balancesOf(attackerAddress);

      // --- attack, fully atomic: 1001/1001 first deposit, donate 1e18, sync ---
      await attackerContract.attack(MIN_INITIAL, donation);

      expect(await pool.liquidity(attackerAddress)).to.equal(1n);
      const [donatedA, donatedB] = await reservesOf();
      expect(donatedA).to.equal(MIN_INITIAL + donation);
      expect(donatedB).to.equal(MIN_INITIAL + donation);
      // Without the lock the whole supply would be these 1001 shares.
      expect(await pool.totalLiquidity()).to.equal(MIN_INITIAL);

      // --- victim deposits the same size as the attacker's donation ---
      await pool.connect(victim).addLiquidity(victimDeposit, victimDeposit);

      // Pre-fix this minted floor(1e18 * 1001 / (1e18 + 1001)) == 1000 shares for a
      // 1-share supply owned entirely by the attacker... with no lock it would have
      // been 0 shares. The locked float keeps the victim's mint rate sane.
      expect(await pool.liquidity(victim.address)).to.equal(1000n);
      expect(await pool.totalLiquidity()).to.equal(MIN_INITIAL + 1000n);

      // --- attacker exits, then the victim exits ---
      await attackerContract.connect(attacker).exit();
      const afterExit = await balancesOf(attackerAddress);

      const [victimStartA, victimStartB] = await balancesOf(victim.address);
      await pool.connect(victim).removeLiquidity(1000n);
      const [victimEndA, victimEndB] = await balancesOf(victim.address);

      // The victim recovers >99.9% of both legs, instead of losing everything.
      expect((victimEndA - victimStartA) * 1000n).to.be.greaterThanOrEqual(victimDeposit * 999n);
      expect((victimEndB - victimStartB) * 1000n).to.be.greaterThanOrEqual(victimDeposit * 999n);

      // The attacker's donation is largely captured by the locked shares, so the
      // attack is unprofitable: strictly less comes back than went in.
      expect(afterExit[0] - funded[0]).to.equal(999500249875062n - donation - MIN_INITIAL);
      expect(afterExit[0] - funded[0]).to.be.lessThan(0n);
      expect(afterExit[1] - funded[1]).to.be.lessThan(0n);

      // The 1000 locked shares stay behind as a permanent floor for the next LP.
      expect(await pool.totalLiquidity()).to.equal(MINIMUM_LIQUIDITY);
    });

    it("reverts instead of minting zero shares for a deposit dusted by a donation", async function () {
      await attackerContract.attack(MIN_INITIAL, E18);
      // 1000 wei is worth far less than a single share now.
      await expect(pool.connect(victim).addLiquidity(1000n, 1000n)).to.be.revertedWith(
        "Insufficient liquidity minted"
      );
    });

    it("leaves the attacker with only their own share when nothing is donated", async function () {
      await attackerContract.attack(MIN_INITIAL, 0n);
      await pool.connect(victim).addLiquidity(MIN_INITIAL, MIN_INITIAL);

      // Symmetric deposits => symmetric shares, the locked minimum aside.
      expect(await pool.liquidity(victim.address)).to.equal(MIN_INITIAL);
      expect(await pool.totalLiquidity()).to.equal(2n * MIN_INITIAL);
    });
  });

  describe("swaps keep working against the synced reserves", function () {
    it("moves the reserves by exactly the paid amounts", async function () {
      await pool.connect(lp1).addLiquidity(100000n, 100000n);

      const amountOut = await pool.connect(victim).swap.staticCall(tokenAAddress, 1000n, 0);
      expect(amountOut).to.equal(987n);

      await pool.connect(victim).swap(tokenAAddress, 1000n, amountOut);

      const [reserveA, reserveB] = await reservesOf();
      expect(reserveA).to.equal(101000n);
      expect(reserveB).to.equal(100000n - amountOut);
    });
  });
});
