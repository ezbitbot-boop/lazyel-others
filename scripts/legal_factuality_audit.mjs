// Loaded for legal documents and when the direct-write shortcut cannot establish scope.
import fs from "node:fs";
import { dirname, join } from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));

function shouldAudit(file, trigger) {
	if (!/\.(md|txt)$/i.test(file)) return false;
	if (trigger.test(file)) return true;
	try {
		return trigger.test(fs.readFileSync(file, "utf8").slice(0, 2000));
	} catch {
		return false;
	}
}

export function auditTarget(file, trigger, { cwd, env }) {
	const result = { status: 0, stdout: "", stderr: "" };
	if (!file || !fs.existsSync(file) || !shouldAudit(file, trigger)) return result;

	const script = join(root, "scripts", "verify_legal_factuality.py");
	if (!fs.existsSync(script)) {
		result.stderr = `[LEGAL FACTUALITY GUARD] NOT_CHECKED: verifier 스크립트 없음 (${script}) — 법률 사실관계 검증이 수행되지 않았습니다.\n`;
		return result;
	}
	const dir = dirname(file);
	const source = ["facts.json", "facts.md", "facts.txt", "evidence.json", "evidence.txt", "evidence.md", "source.md", "source.txt"]
		.map(name => join(dir, name)).find(p => fs.existsSync(p));
	const ledger = [join(dir, "claim-ledger.md"), join(dir, "claim_ledger.md"), join(cwd, "claim-ledger.md"), join(cwd, "claim_ledger.md")]
		.find(p => fs.existsSync(p));
	const args = [script, file, "--json"];
	if (source) args.push("--source", source);
	if (ledger) args.push("--claim-ledger", ledger);

	const candidates = process.platform === "win32" ? ["python", "py", "python3"] : ["python3", "python"];
	let res;
	for (const py of candidates) {
		res = spawnSync(py, args, { cwd: root, env, encoding: "utf8", windowsHide: true });
		if (!res.error && res.status !== 9009) break;
	}
	if (res.error) {
		result.stderr = "[LEGAL FACTUALITY GUARD] UNAVAILABLE: python 실행 불가 — 검증이 수행되지 않았습니다 (무자격 통과 아님).\n";
	} else if (res.status !== 0) {
		let reason = "법률 사실관계 및 조문/판례 검증 실패";
		try {
			const data = JSON.parse(res.stdout);
			if (data.errors && data.errors.length > 0) reason = data.errors.join("; ");
		} catch {
			reason = res.stderr || res.stdout || reason;
		}
		result.status = 1;
		result.stderr = `[LEGAL FACTUALITY GUARD] FAIL_CLOSED: ${reason}\n[HINT] 허위 조문 번호(예: 민법 1118조 초과) 및 가짜 판례 번호를 수정하십시오.\n`;
	}
	return result;
}
