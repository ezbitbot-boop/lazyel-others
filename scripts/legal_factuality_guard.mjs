#!/usr/bin/env node
/**
 * legal_factuality_guard.mjs — PostToolUse Legal and Precedent Hallucination Guard
 * Inspects newly written legal drafts, ruling analyses, and legal texts for
 * fabricated statute article numbers (e.g. 민법 제1500조) and fake precedents.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { stdin } from "node:process";

function readStdin(limitMs) {
	return new Promise((resolve) => {
		if (stdin.isTTY) {
			resolve("");
			return;
		}
		const chunks = [];
		let settled = false;
		const finish = (value) => {
			if (settled) return;
			settled = true;
			clearTimeout(timer);
			stdin.removeAllListeners();
			resolve(value);
		};
		const timer = setTimeout(() => finish(Buffer.concat(chunks).toString("utf8")), limitMs);
		stdin.on("data", (chunk) => chunks.push(chunk));
		stdin.on("end", () => finish(Buffer.concat(chunks).toString("utf8")));
		stdin.on("error", () => finish(""));
	});
}

function tryParseJson(text) {
	if (!text) return undefined;
	const t = text.trim();
	if (!t.startsWith("{") && !t.startsWith("[")) return undefined;
	try {
		return JSON.parse(t);
	} catch {
		return undefined;
	}
}

function collectSources(input, env, argv) {
	const sources = [];
	const push = (text, label) => {
		if (text) sources.push({ text, parsed: tryParseJson(text), label });
	};
	for (const k of ["ANTIGRAVITY_TOOL_INPUT", "TOOL_INPUT", "ANTIGRAVITY_TARGET_FILE", "TARGET_FILE"]) {
		if (env[k]) push(env[k], `env:${k}`);
	}
	if (input && typeof input === "object") sources.push({ parsed: input, label: "event" });
	else push(input, "event");
	for (const arg of argv) push(arg, "argv");
	return sources;
}

const TARGET_KEY_RE = /^(file_path|filepath|path|target|target_file|targetfile|target_path|targetpath|output|file|filename)$/i;
const PATH_LIKE_RE = /([^\s"'`<>|;&]+[\/\\][^\s"'`<>|;&]+\.(?:md|html|txt|json))/i;

function extractTargetFromNode(node, out) {
	if (Array.isArray(node)) {
		for (const item of node) extractTargetFromNode(item, out);
		return;
	}
	if (!node || typeof node !== "object") return;
	for (const [key, value] of Object.entries(node)) {
		if (typeof value === "string" && value) {
			if (TARGET_KEY_RE.test(key)) out.push(value);
		} else if (value && typeof value === "object") {
			extractTargetFromNode(value, out);
		}
	}
}

function extractTarget(sources, env, cwd) {
	const explicit = env.ANTIGRAVITY_TARGET_FILE || env.TARGET_FILE;
	if (explicit) return path.resolve(cwd, explicit);
	for (const s of sources) {
		if (s.parsed !== undefined) {
			// Native edit_file's Target is replaced text, not the edited file.
			const args = s.parsed?.toolCall?.args;
			const file = args?.TargetFile ?? args?.Path ?? args?.file_path;
			if (typeof file === "string" && file) {
				const workspace = s.parsed.cwd || s.parsed.workspacePaths?.[0];
				return path.resolve(cwd, typeof workspace === "string" ? workspace : ".", file);
			}
			const found = [];
			extractTargetFromNode(s.parsed, found);
			if (found.length > 0) return path.resolve(cwd, found[0]);
		}
	}
	for (const s of sources) {
		const m = (s.text ?? JSON.stringify(s.parsed)).match(PATH_LIKE_RE);
		if (m) return path.resolve(cwd, m[1]);
	}
	return "";
}

const LEGAL_TRIGGER_RE = /소장|준비서면|고소장|내용증명|판결|판례|조문|민법|형법|법률|legal|draft|court/i;

// Only bypass the domain handler for a complete, unambiguous native write.
// The tool's intended bytes alone are not proof of what landed on disk.
function ordinaryWrite(sources, file) {
	if (sources.length !== 1 || sources[0].label !== "event") return false;
	const event = sources[0].parsed;
	const call = event?.toolCall;
	if (!/^(write_file|write_to_file|WriteFile|WriteToFile)$/.test(call?.name)) return false;
	const args = call.args;
	if (!args || Object.keys(args).length !== 2 || typeof args.TargetFile !== "string" || !args.TargetFile) return false;
	const text = args.CodeContent;
	if (typeof text !== "string" || text.length > 2000 || text.includes("\0") ||
		!/\.(md|txt)$/i.test(file) || LEGAL_TRIGGER_RE.test(file) || LEGAL_TRIGGER_RE.test(text)) return false;
	const targets = [];
	extractTargetFromNode(event, targets);
	if (targets.length !== 1 || targets[0] !== args.TargetFile) return false;
	let fd;
	try {
		if (!fs.lstatSync(file).isFile()) return false;
		fd = fs.openSync(file, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW | fs.constants.O_NONBLOCK);
		const stat = fs.fstatSync(fd);
		if (!stat.isFile() || stat.size !== Buffer.byteLength(text)) return false;
		const bytes = Buffer.allocUnsafe(stat.size + 1);
		const n = fs.readSync(fd, bytes, 0, bytes.length, 0);
		return n === stat.size && bytes.subarray(0, n).equals(Buffer.from(text));
	} catch {
		return false;
	} finally {
		if (fd !== undefined) fs.closeSync(fd);
	}
}

// Accept a parsed event (in-process host) or raw JSON (registered CLI).
export async function runLegalPostToolUse(event, { env = process.env, cwd = process.cwd(), argv = [] } = {}) {
	const sources = collectSources(event, env, argv);
	const file = extractTarget(sources, env, cwd);
	if (ordinaryWrite(sources, file)) return { status: 0, stdout: "", stderr: "" };
	const { auditTarget } = await import("./legal_factuality_audit.mjs");
	return auditTarget(file, LEGAL_TRIGGER_RE, { cwd, env });
}

function isCliEntry() {
	if (typeof import.meta.main === "boolean") return import.meta.main;
	try {
		return fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url);
	} catch {
		return false;
	}
}

if (isCliEntry()) {
	const result = await runLegalPostToolUse(await readStdin(1500), { argv: process.argv.slice(2) });
	if (result.stderr) process.stderr.write(result.stderr);
	if (result.stdout) process.stdout.write(result.stdout);
	process.exitCode = result.status;
}
