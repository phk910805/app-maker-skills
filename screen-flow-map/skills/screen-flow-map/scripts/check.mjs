#!/usr/bin/env node
// 화면 흐름 폴더를 게시 전에 한 번 훑는다. 의존성 없음(node 18 이상). 아무 파일도 고치지 않는다.
//
//   node check.mjs <흐름 폴더> [--since <git 기준>] [--src <소스 폴더>] [--page <파일>]
//     예) node check.mjs design/flows
//         node check.mjs design/flows --since v1.3 --src src/
//
// 보는 것
//   1. 페이지 데이터 꼴(그리는 코드가 모르는 값, 빠진 필드, 목록에 안 보이는 경우)
//   2. 그림: 페이지가 가리키는데 파일이 없는 것(= "캡처 예정" 자리. 시뮬레이터 묶음 / 기기 묶음으로 나눔),
//            파일은 있는데 작업 중 판도, 굳힌 어느 버전도 가리키지 않는 것(지워도 되는 후보)
//   3. 굳힌 버전: 가리키는 그림이 없어졌거나, 굳힌 뒤 덮어써진 것(지문이 다름)
//   4. coverage.tsv: 상태별 수, capture인데 파일이 없는 행, 없는 경우 id, 남은 none(자리 있음 / 페이지에도 없음),
//      페이지가 쓰는데 표에 없는 그림·id
//   5. git이 있으면: captured_build(git 태그·커밋) 뒤에 code 파일이 바뀐 행 = 낡은 캡처
//      --since를 주면: 그 기준 뒤에 바뀐 소스 파일, 그 파일을 가리키는 행(다시 볼 행), 어느 행도 가리키지 않는 바뀐 파일
// 끝 코드: 오류가 있으면 1, 없으면 0. 알림은 끝 코드를 바꾸지 않는다.

import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import crypto from "node:crypto";
import { execFileSync } from "node:child_process";

const BEGIN = "/*DATA-BEGIN*/", END = "/*DATA-END*/";
const IMG_EXT = /\.(jpe?g|png|webp|gif)$/i;
const STATUSES = ["capture", "drawn", "text", "none", "skip"];
const COLUMNS = ["id", "name", "code", "status", "case", "image", "captured_build", "note"];
const KNOWN = {
  t: ["i", "w", "v"], kind: ["app", "sys"],
  els: ["h", "p", "btn", "btn2", "row", "input", "grid", "bar", "toast", "code"],
  mark: [null, "next", "warn", "old"], tone: ["", "warn", "next"],
};

// ── 인자 ──
const argv = process.argv.slice(2), opt = { since: "", src: "", page: "" }, pos = [];
for (let i = 0; i < argv.length; i++) {
  if (argv[i] === "--since") opt.since = argv[++i] || "";
  else if (argv[i] === "--src") opt.src = argv[++i] || "";
  else if (argv[i] === "--page") opt.page = argv[++i] || "";
  else pos.push(argv[i]);
}
if (!pos[0]) {
  console.log("쓰는 법: node check.mjs <흐름 폴더> [--since <git 기준>] [--src <소스 폴더>] [--page <파일>]");
  process.exit(2);
}
const DIR = path.resolve(pos[0]);
let errors = 0, notes = 0;
const err = s => { errors++; console.log("  [오류] " + s); };
const info = s => { notes++; console.log("  [알림] " + s); };
const line = s => console.log(s);
const strip = s => String(s).replace(/^\.?\/?img\//, "");

// ── 페이지 ──
function findPage() {
  if (opt.page) return path.resolve(DIR, opt.page);
  const first = path.join(DIR, "screen-flows.html");
  if (fs.existsSync(first)) return first;
  const cands = fs.readdirSync(DIR).filter(f => /\.html?$/i.test(f)).map(f => path.join(DIR, f))
    .filter(p => fs.readFileSync(p, "utf8").includes(BEGIN));
  if (cands.length === 1) return cands[0];
  throw new Error(cands.length ? "데이터 표지가 든 HTML이 여럿입니다(--page로 고르세요): " + cands.map(p => path.basename(p)).join(", ")
    : "데이터 표지(" + BEGIN + ")가 든 HTML이 없습니다: " + DIR);
}
function readWork(file) {
  const html = fs.readFileSync(file, "utf8");
  const a = html.indexOf(BEGIN), b = html.indexOf(END);
  if (a < 0 || b < 0 || b < a) throw new Error("데이터 표지를 찾지 못했습니다.");
  const ctx = vm.createContext({});
  vm.runInContext(html.slice(a + BEGIN.length, b), ctx, { filename: path.basename(file) + " (데이터 구간)", timeout: 5000 });
  if (!ctx.WORK || typeof ctx.WORK !== "object") throw new Error("데이터 구간이 WORK를 만들지 않았습니다.");
  // JSON으로 바꾸면 사라지거나 바뀌는 값(함수·undefined·NaN)이 있으면 굳힌 버전이 작업 중 판과 달라진다.
  const bad = [];
  (function scan(x, at) {
    const t = typeof x;
    if (t === "function" || t === "undefined" || t === "symbol" || t === "bigint") { bad.push(at + " = " + t); return; }
    if (t === "number" && !Number.isFinite(x)) { bad.push(at + " = " + x); return; }
    if (x && t === "object") Object.keys(x).forEach(k => scan(x[k], at + (Array.isArray(x) ? "[" + k + "]" : "." + k)));
  })(ctx.WORK, "WORK");
  if (bad.length) throw new Error("JSON으로 바꾸면 달라지는 값 " + bad.length + "개: " + bad.slice(0, 5).join(" / "));
  return JSON.parse(JSON.stringify(ctx.WORK));
}
function walk(bundle, fn) {
  (bundle.cases || []).forEach(c => {
    (function go(n, at) {
      fn(n && n.item, at, n, c.id);
      ((n && n.kids) || []).forEach((k, i) => go(Array.isArray(k) ? k[1] : null, at + " › " + ((Array.isArray(k) && k[0]) || i)));
    })(c.root, c.id || "?");
  });
}
function lint(bundle) {
  const w = [], ids = new Set(), grouped = new Set();
  if (!Array.isArray(bundle.cases) || !bundle.cases.length) w.push("cases가 비었습니다");
  (bundle.cases || []).forEach(c => {
    if (!c.id || !c.name || !c.root) w.push("경우의 id·name·root 빠짐: " + (c.id || "?"));
    if (ids.has(c.id)) w.push("경우 id가 겹침: " + c.id);
    ids.add(c.id);
  });
  (bundle.groups || []).forEach(g => (g[1] || []).forEach(id => { grouped.add(id); if (!ids.has(id)) w.push("groups의 " + id + "가 cases에 없음"); }));
  ids.forEach(id => { if (!grouped.has(id)) w.push("경우 " + id + "가 groups에 없음(목록에 안 보임)"); });
  walk(bundle, (it, at, n) => {
    if (!n || !it) { w.push(at + ": 마디나 칸이 비었음"); return; }
    if (!KNOWN.t.includes(it.t)) w.push(at + ": 모르는 t " + JSON.stringify(it.t));
    if (it.t === "i" && (typeof it.src !== "string" || !it.src.startsWith("img/") || typeof it.name !== "string")) w.push(at + ": 캡처의 src(img/…)·name 빠짐");
    if (it.t === "w") {
      if (!KNOWN.kind.includes(it.kind)) w.push(at + ": 모르는 kind " + JSON.stringify(it.kind));
      if (!Array.isArray(it.els)) w.push(at + ": els 없음");
      else it.els.forEach(x => { if (!Array.isArray(x) || !KNOWN.els.includes(x[0])) w.push(at + ": 모르는 조각 " + JSON.stringify(x)); });
    }
    if (it.t === "v") { if (typeof it.text !== "string") w.push(at + ": 글 없음"); if (!KNOWN.tone.includes(it.tone || "")) w.push(at + ": 모르는 색 " + JSON.stringify(it.tone)); }
    else if (!KNOWN.mark.includes(it.mark === undefined ? null : it.mark)) w.push(at + ": 모르는 mark " + JSON.stringify(it.mark));
    if (n.kids && !Array.isArray(n.kids)) w.push(at + ": kids가 배열이 아님");
    ((Array.isArray(n.kids) && n.kids) || []).forEach(k => {
      if (!Array.isArray(k) || typeof k[0] !== "string" || !k[1]) w.push(at + ": 가지 꼴이 [글, 마디, 색]이 아님");
      else if (!KNOWN.tone.includes(k[2] == null ? "" : k[2])) w.push(at + ": 모르는 가지 색 " + JSON.stringify(k[2]));
    });
  });
  return w;
}
// 칸 목록: [{src, name, id, device, case}]
function shots(bundle) {
  const out = [];
  walk(bundle, (it, at, n, cid) => { if (it && it.t === "i" && typeof it.src === "string") out.push({ src: it.src, name: it.name, id: it.id || "", device: !!it.device, case: cid }); });
  return out;
}
function sha1(file) { return "sha1:" + crypto.createHash("sha1").update(fs.readFileSync(file)).digest("hex"); }

let page, work;
try {
  page = findPage();
  work = readWork(page);
} catch (e) {
  console.log("멈춤: " + e.message);
  process.exit(1);
}

const caseIds = new Set((work.cases || []).map(c => c.id));
const shown = path.relative(process.cwd(), page);
line("페이지: " + (shown.startsWith("..") || path.isAbsolute(shown) ? page : shown) + " · 경우 " + caseIds.size + "개 · 라벨 \"" + (work.label || "") + "\"");
const wl = lint(work);
wl.forEach(err);

// ── 그림 ──
const disk = [];
(function list(rel) {
  const abs = path.join(DIR, rel);
  if (!fs.existsSync(abs)) return;
  fs.readdirSync(abs, { withFileTypes: true }).forEach(d => {
    const r = rel + "/" + d.name;
    if (d.isDirectory()) list(r); else if (IMG_EXT.test(d.name)) disk.push(r);
  });
})("img");
const onDisk = new Set(disk);
const workShots = shots(work);
const workSrcs = new Set(workShots.map(s => s.src));
const pendingShots = [], seenPending = new Set();
workShots.forEach(s => { if (!onDisk.has(s.src) && !seenPending.has(s.src)) { seenPending.add(s.src); pendingShots.push(s); } });
line("\n[작업 중 판] 캡처 칸 " + workShots.length + " (그림 " + [...workSrcs].filter(s => onDisk.has(s)).length + "장 있음 · 캡처 예정 " + pendingShots.length + "장)");
const sim = pendingShots.filter(s => !s.device), dev = pendingShots.filter(s => s.device);
if (sim.length) { line("  캡처 예정 — 시뮬레이터·에뮬레이터·브라우저 묶음 " + sim.length); sim.forEach(s => line("    " + s.src + "  " + s.name + (s.id ? " [" + s.id + "]" : "") + "  (" + s.case + ")")); }
if (dev.length) { line("  캡처 예정 — 기기 묶음 " + dev.length); dev.forEach(s => line("    " + s.src + "  " + s.name + (s.id ? " [" + s.id + "]" : "") + "  (" + s.case + ")")); }

// ── 굳힌 버전 ──
const allRefs = new Set(workSrcs);
const idx = path.join(DIR, "versions", "index.json");
let versions = [];
if (fs.existsSync(idx)) {
  try { versions = JSON.parse(fs.readFileSync(idx, "utf8")); if (!Array.isArray(versions)) throw new Error("배열이 아님"); }
  catch (e) { err("versions/index.json을 읽지 못함: " + e.message); versions = []; }
}
line("\n[굳힌 버전] " + (versions.length ? versions.map(v => v.id).join(", ") : "없음"));
versions.forEach(v => {
  const p = path.join(DIR, v.file || "");
  if (!v.file || !fs.existsSync(p)) { err(v.id + ": index가 가리키는 파일이 없음 " + v.file); return; }
  let b;
  try { b = JSON.parse(fs.readFileSync(p, "utf8")); } catch (e) { err(v.id + ": JSON을 읽지 못함"); return; }
  const lw = lint(b); lw.forEach(x => err(v.id + ": " + x));
  const srcs = [...new Set(shots(b).map(s => s.src))];
  srcs.forEach(s => allRefs.add(s));
  const hashes = b.images || {};
  let gone = 0, changed = 0;
  Object.keys(hashes).forEach(src => {
    const f = path.join(DIR, src);
    if (!fs.existsSync(f)) { gone++; err(v.id + ": 굳힐 때 있던 그림이 없어짐 " + src); }
    else if (sha1(f) !== hashes[src]) { changed++; err(v.id + ": 굳힌 뒤 덮어써진 그림 " + src + " (새 캡처는 새 이름으로)"); }
  });
  line("  " + v.id + ": 경우 " + (b.cases || []).length + " · 그림 " + Object.keys(hashes).length + "장 · 없어짐 " + gone + " · 바뀜 " + changed + " · 꼴 오류 " + lw.length);
});

const unused = disk.filter(d => !allRefs.has(d)).sort();
line("\n[그림 폴더] 파일 " + disk.length + " · 어느 판도 안 쓰는 것 " + unused.length);
unused.forEach(u => info("안 쓰임(지우거나 게시에서 뺄 후보): " + u));

// ── coverage.tsv ──
const covFile = path.join(DIR, "coverage.tsv");
let rows = [];
if (!fs.existsSync(covFile)) {
  line("\n[coverage.tsv] 없음");
  info("coverage.tsv가 없습니다. 빠진 화면을 찾으려면 코드에서 뽑은 전수 목록이 필요합니다.");
} else {
  const lines = fs.readFileSync(covFile, "utf8").split(/\r?\n/).filter(l => l.trim() && !l.startsWith("#"));
  const headCols = (lines.shift() || "").split("\t").map(s => s.trim());
  const miss = COLUMNS.filter(c => !headCols.includes(c));
  if (miss.length) err("coverage.tsv에 없는 열: " + miss.join(", "));
  rows = lines.map((l, i) => {
    const cells = l.split("\t"), r = { _line: i + 2 };
    headCols.forEach((c, j) => { r[c] = (cells[j] || "").trim(); });
    return r;
  });
  const split = s => String(s || "").split(/[,;]\s*/).map(x => x.trim()).filter(Boolean);
  const count = {}; STATUSES.forEach(s => { count[s] = 0; });
  const seen = new Set();
  line("\n[coverage.tsv] 행 " + rows.length);
  rows.forEach(r => {
    if (!r.id) err(r._line + "줄: id가 비었음");
    else if (seen.has(r.id)) err(r._line + "줄: id가 겹침 " + r.id);
    seen.add(r.id);
    if (!STATUSES.includes(r.status)) err(r.id + ": 모르는 status \"" + r.status + "\" (capture / drawn / text / none / skip)");
    else count[r.status]++;
    split(r.case).forEach(c => { if (!caseIds.has(c)) err(r.id + ": 페이지에 없는 경우 id " + c); });
    if (r.status === "capture") {
      const imgs = split(r.image);
      if (!imgs.length) err(r.id + ": capture인데 image가 비었음");
      const lost = imgs.filter(f => !onDisk.has("img/" + strip(f)));
      if (lost.length) err(r.id + ": capture인데 그림 파일이 없음 " + lost.join(", "));
    }
    if (r.status === "skip" && !r.note) info(r.id + ": skip이면 note에 까닭을 적습니다");
  });
  line("  " + STATUSES.map(s => s + " " + count[s]).join(" · ") + "  (끝 기준: skip을 뺀 모든 행이 capture)");
  const none = rows.filter(r => r.status === "none");
  const placed = none.filter(r => split(r.case).length), absent = none.filter(r => !split(r.case).length);
  if (placed.length) { line("  none — 페이지에 자리 있음(찍기만 하면 됨) " + placed.length); placed.forEach(r => line("    " + r.id + "  " + r.name + (r.image ? "  → " + r.image : ""))); }
  if (absent.length) { line("  none — 페이지에도 없음(가지부터 더할 것) " + absent.length); absent.forEach(r => line("    " + r.id + "  " + r.name + "  (" + r.code + ")")); }
  const pend = rows.filter(r => r.status === "drawn" || r.status === "text");
  if (pend.length) line("  drawn·text — 캡처로 바꿀 것 " + pend.length + ": " + pend.map(r => r.id).join(", "));

  // 페이지 ↔ 표
  const covImgs = new Set(rows.flatMap(r => split(r.image).map(f => "img/" + strip(f))));
  const notInTable = [...workSrcs].filter(s => !covImgs.has(s)).sort();
  if (notInTable.length) info("페이지가 쓰는데 표의 image 열에 없는 그림 " + notInTable.length + ": " + notInTable.map(strip).join(", "));
  const pageIds = new Set();
  walk(work, it => { if (it && it.id) pageIds.add(it.id); });
  const idsNotInTable = [...pageIds].filter(x => !seen.has(x)).sort();
  if (idsNotInTable.length) info("페이지 칸의 id 중 표에 없는 것: " + idsNotInTable.join(", "));
}

// ── git: 낡은 캡처와 --since ──
let top = "";
try { top = execFileSync("git", ["rev-parse", "--show-toplevel"], { cwd: DIR, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim(); } catch (e) { /* git 밖 */ }
const git = args => execFileSync("git", args, { cwd: top, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
const codeEntries = r => String(r.code || "").split(/[,;]\s*/).map(x => x.trim().replace(/:\d[\d\-,]*$/, "")).filter(Boolean);
const spec = e => ":(top,glob)**/" + e.replace(/^\.?\//, "");
const isRef = ref => { try { git(["rev-parse", "--verify", "--quiet", ref + "^{commit}"]); return true; } catch (e) { return false; } };

if (rows.length) {
  if (!top) line("\n[낡은 캡처] git 저장소가 아니라 판정하지 않음");
  else {
    const caps = rows.filter(r => r.status === "capture" && r.captured_build && codeEntries(r).length);
    const stale = [], unknown = new Set();
    caps.forEach(r => {
      const ref = r.captured_build.split(/\s*\/\s*/).pop();
      if (!isRef(ref)) { unknown.add(ref); return; }
      let hit = "";
      try { hit = git(["log", "-1", "--format=%h %ad", "--date=short", ref + "..HEAD", "--", ...codeEntries(r).map(spec)]); } catch (e) { /* 경로 없음 */ }
      if (hit) stale.push(r.id + "  " + r.name + "  (" + ref + " 뒤 " + hit + "에 코드가 바뀜)");
    });
    line("\n[낡은 캡처] 캡처 행 " + caps.length + " 중 낡음 " + stale.length + (unknown.size ? " · 판정 못 함 " + [...unknown].join(", ") + " (captured_build가 git 태그·커밋이 아님)" : ""));
    stale.forEach(s => info("낡음: " + s));
  }
}

if (opt.since) {
  line("\n[--since " + opt.since + "] 그 뒤에 바뀐 소스" + (opt.src ? " (" + opt.src + ")" : ""));
  if (!top) err("git 저장소가 아닙니다");
  else if (!isRef(opt.since)) err("git 기준을 찾지 못함: " + opt.since);
  else {
    const real = p => { try { return fs.realpathSync(p); } catch (e) { return p; } };
    const where = opt.src ? ["--", path.relative(real(top), real(path.resolve(opt.src))) || "."] : [];
    const changed = new Set();
    git(["diff", "--name-only", opt.since, ...where]).split("\n").filter(Boolean).forEach(f => changed.add(f));
    git(["ls-files", "--others", "--exclude-standard", ...where]).split("\n").filter(Boolean).forEach(f => changed.add(f + " (새 파일)"));
    const files = [...changed].sort();
    const matches = (f, e) => { const g = f.replace(/ \(새 파일\)$/, ""), x = e.replace(/^\.?\//, ""); return g === x || g.endsWith("/" + x); };
    const reread = rows.filter(r => codeEntries(r).some(e => files.some(f => matches(f, e))));
    const orphan = files.filter(f => !rows.some(r => codeEntries(r).some(e => matches(f, e))));
    line("  바뀐 파일 " + files.length + " · 다시 볼 행 " + reread.length + " · 어느 행도 가리키지 않는 파일 " + orphan.length);
    reread.forEach(r => line("    다시 볼 행: " + r.id + "  " + r.name + "  [" + r.status + "]  (" + r.code + ")"));
    orphan.forEach(f => line("    표에 없는 파일: " + f + "  → 새 화면·창·토스트가 생겼는지 본다"));
  }
}

line("\n결과: 오류 " + errors + " · 알림 " + notes);
process.exitCode = errors ? 1 : 0;
