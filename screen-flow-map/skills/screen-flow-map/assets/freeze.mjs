#!/usr/bin/env node
// 화면 흐름 페이지의 "작업 중" 판을 배포 버전으로 굳힌다. 의존성 없음(node 18 이상).
// 이 파일을 페이지(screen-flows.html)와 같은 폴더에 두고, 스토어에 출시된 날 한 번 돌린다.
//
//   node freeze.mjs <버전> "<라벨>" <출시일 YYYY-MM-DD> ["메모"] [--force] [--page <파일>]
//     예) node freeze.mjs 1.3 "1.3 (15)" 2026-04-02
//         node freeze.mjs 1.3 "1.3 (15)" 2026-04-02 "안드로이드는 04-06 출시"
//
// 하는 일
//   versions/<버전>.json            그때의 페이지 데이터 + id·label·released·frozen_from·frozen_at·images(그림 지문)
//   versions/index.json             버전 목록(새것부터). 페이지 제목 옆 버전 고르기가 이 파일을 읽는다
//   versions/<버전>.coverage.tsv    그때의 coverage.tsv(저장소 기록용. 게시하지 않는다)
//
// 지키는 것
//   - 이미 굳힌 버전은 --force 없이 다시 쓰지 않는다(굳힌 기록은 고치지 않는다).
//   - 데이터 꼴이 그리는 코드와 맞지 않으면 아무것도 쓰지 않고 멈춘다(옛 버전이 깨져 보이지 않게).
//   - 그 버전이 가리키는 그림마다 지문(sha1)을 남긴다. 나중에 그림을 덮어쓰거나 지우면 check.mjs가 찾아낸다.
//
// 페이지의 /*DATA-BEGIN*/ … /*DATA-END*/ 구간만 떼어 node vm으로 돌린다(그 구간은 DOM을 쓰지 않는다).

import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import crypto from "node:crypto";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const DIR = path.dirname(fileURLToPath(import.meta.url));
const VDIR = path.join(DIR, "versions");
const INDEX = path.join(VDIR, "index.json");
const BEGIN = "/*DATA-BEGIN*/", END = "/*DATA-END*/";

// 그리는 코드(페이지 아래쪽)가 알아듣는 값. 그리는 코드에 새 꼴을 더하면 여기도 더한다.
const KNOWN = {
  t: ["i", "w", "v"],
  kind: ["app", "sys"],
  els: ["h", "p", "btn", "btn2", "row", "input", "grid", "bar", "toast", "code"],
  mark: [null, "next", "warn", "old"],
  tone: ["", "warn", "next"],
};

function findPage(explicit) {
  if (explicit) {
    const p = path.resolve(explicit);
    if (!fs.existsSync(p)) throw new Error("페이지 파일이 없습니다: " + explicit);
    return p;
  }
  const first = path.join(DIR, "screen-flows.html");
  if (fs.existsSync(first)) return first;
  const cands = fs.readdirSync(DIR).filter(f => /\.html?$/i.test(f))
    .map(f => path.join(DIR, f)).filter(p => fs.readFileSync(p, "utf8").includes(BEGIN));
  if (cands.length === 1) return cands[0];
  if (!cands.length) throw new Error("이 폴더에 데이터 표지(" + BEGIN + ")가 든 HTML이 없습니다. --page로 알려 주세요.");
  throw new Error("데이터 표지가 든 HTML이 여럿입니다: " + cands.map(p => path.basename(p)).join(", ") + ". --page로 하나를 고르세요.");
}

function readWork(html, name) {
  const a = html.indexOf(BEGIN), b = html.indexOf(END);
  if (a < 0 || b < 0 || b < a) throw new Error("데이터 표지(" + BEGIN + " … " + END + ")를 찾지 못했습니다.");
  if (html.indexOf(BEGIN, a + 1) >= 0 || html.indexOf(END, b + 1) >= 0) throw new Error("데이터 표지가 둘 이상입니다.");
  const ctx = vm.createContext({});
  vm.runInContext(html.slice(a + BEGIN.length, b), ctx, { filename: name + " (데이터 구간)", timeout: 5000 });
  if (!ctx.WORK || typeof ctx.WORK !== "object") throw new Error("데이터 구간이 WORK를 만들지 않았습니다.");
  return roundTrip(ctx.WORK);
}

// JSON으로 바꿔도 같은지 본다(함수·undefined·NaN이 있으면 멈춤).
function roundTrip(x) {
  const back = JSON.parse(JSON.stringify(x));
  const diffs = [];
  (function same(a, b, at) {
    const ta = typeof a;
    if (ta === "function" || ta === "undefined" || ta === "symbol" || ta === "bigint") { diffs.push(at + " = " + ta); return; }
    if (ta === "number" && !Number.isFinite(a)) { diffs.push(at + " = " + a); return; }
    if (a === null || ta !== "object") { if (a !== b) diffs.push(at); return; }
    if (Array.isArray(a)) {
      if (!Array.isArray(b) || a.length !== b.length) { diffs.push(at + " 길이"); return; }
      a.forEach((v, i) => same(v, b[i], at + "[" + i + "]"));
      return;
    }
    for (const k of Object.keys(a)) {
      if (!(k in b)) { diffs.push(at + "." + k + " = " + typeof a[k]); continue; }
      same(a[k], b[k], at + "." + k);
    }
  })(x, back, "WORK");
  if (diffs.length) throw new Error("JSON으로 바꾸면 달라지는 값 " + diffs.length + "개: " + diffs.slice(0, 5).join(" / "));
  return back;
}

function walk(bundle, fn) {
  (bundle.cases || []).forEach(c => {
    (function go(n, at) {
      fn(n && n.item, at, n);
      ((n && n.kids) || []).forEach((k, i) => go(Array.isArray(k) ? k[1] : null, at + " › " + ((Array.isArray(k) && k[0]) || i)));
    })(c.root, c.id || "?");
  });
}

// 그리는 코드가 읽는 필드가 다 있는지, 모르는 꼴이 없는지.
function lint(bundle) {
  const w = [];
  if (!Array.isArray(bundle.cases) || !bundle.cases.length) w.push("cases가 비었습니다");
  const ids = new Set();
  (bundle.cases || []).forEach(c => {
    if (!c.id || !c.name || !c.root) w.push("경우의 id·name·root 빠짐: " + (c.id || "?"));
    if (ids.has(c.id)) w.push("경우 id가 겹침: " + c.id);
    ids.add(c.id);
  });
  const grouped = new Set();
  (bundle.groups || []).forEach(g => (g[1] || []).forEach(id => { grouped.add(id); if (!ids.has(id)) w.push("groups의 " + id + "가 cases에 없음"); }));
  ids.forEach(id => { if (!grouped.has(id)) w.push("경우 " + id + "가 groups에 없음(목록에 안 보임)"); });
  walk(bundle, (it, at, n) => {
    if (!n) { w.push(at + ": 가지 꼴이 [글, 마디, 색]이 아님"); return; }
    if (!it) { w.push(at + ": item 없음"); return; }
    if (!KNOWN.t.includes(it.t)) w.push(at + ": 모르는 t " + JSON.stringify(it.t));
    if (it.t === "i" && (typeof it.src !== "string" || !it.src.startsWith("img/") || typeof it.name !== "string")) w.push(at + ": 캡처의 src(img/…)·name 빠짐");
    if (it.t === "w") {
      if (!KNOWN.kind.includes(it.kind)) w.push(at + ": 모르는 kind " + JSON.stringify(it.kind));
      if (!Array.isArray(it.els)) w.push(at + ": els 없음");
      else it.els.forEach(x => { if (!Array.isArray(x) || !KNOWN.els.includes(x[0])) w.push(at + ": 모르는 조각 " + JSON.stringify(x)); });
    }
    if (it.t === "v") {
      if (typeof it.text !== "string") w.push(at + ": 글 없음");
      if (!KNOWN.tone.includes(it.tone || "")) w.push(at + ": 모르는 색 " + JSON.stringify(it.tone));
    } else if (!KNOWN.mark.includes(it.mark === undefined ? null : it.mark)) w.push(at + ": 모르는 mark " + JSON.stringify(it.mark));
    if (n.kids && !Array.isArray(n.kids)) w.push(at + ": kids가 배열이 아님");
    ((Array.isArray(n.kids) && n.kids) || []).forEach(k => {
      if (!Array.isArray(k) || typeof k[0] !== "string" || !k[1]) w.push(at + ": 가지 꼴이 [글, 마디, 색]이 아님");
      else if (!KNOWN.tone.includes(k[2] == null ? "" : k[2])) w.push(at + ": 모르는 가지 색 " + JSON.stringify(k[2]));
    });
  });
  return w;
}

function imageRefs(bundle) {
  const refs = new Set();
  walk(bundle, it => { if (it && it.t === "i" && typeof it.src === "string") refs.add(it.src); });
  return [...refs].sort();
}

function sha1(file) { return "sha1:" + crypto.createHash("sha1").update(fs.readFileSync(file)).digest("hex"); }

function git(args) { return execFileSync("git", args, { cwd: DIR, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }).trim(); }

function vparts(id) { return String(id).split(/[^0-9]+/).filter(Boolean).map(Number); }
function vcmp(a, b) { const x = vparts(a), y = vparts(b); for (let i = 0; i < Math.max(x.length, y.length); i++) { const d = (x[i] || 0) - (y[i] || 0); if (d) return d; } return 0; }

function readIndex() {
  if (!fs.existsSync(INDEX)) return [];
  const list = JSON.parse(fs.readFileSync(INDEX, "utf8"));
  if (!Array.isArray(list)) throw new Error("versions/index.json이 배열이 아닙니다.");
  return list;
}

function freeze(id, label, released, note, opts) {
  if (!/^[0-9A-Za-z][0-9A-Za-z.\-_]*$/.test(id) || id === "work") throw new Error("버전은 1.3처럼 글자·숫자·점으로(work는 못 씀): " + id);
  if (!label) throw new Error("라벨이 없습니다(예 \"1.3 (15)\").");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(released || "")) throw new Error("출시일은 YYYY-MM-DD 꼴로: " + released);

  const page = findPage(opts.page);
  const out = path.join(VDIR, id + ".json");
  if (fs.existsSync(out) && !opts.force) throw new Error("versions/" + id + ".json이 이미 있습니다. 굳힌 기록은 고치지 않습니다. 정말 다시 굳히려면 --force.");

  const work = readWork(fs.readFileSync(page, "utf8"), path.basename(page));
  const warns = lint(work);
  if (warns.length) {
    warns.forEach(x => console.error("꼴 오류: " + x));
    throw new Error("데이터 꼴 오류 " + warns.length + "개. 고친 뒤 다시 돌리세요(아무것도 쓰지 않았습니다).");
  }

  let head = "";
  try { head = git(["rev-parse", "--short", "HEAD"]); } catch (e) { console.warn("알림: git 기록을 읽지 못했습니다. frozen_from이 비어 있습니다."); }
  if (head) {
    try {
      const dirty = git(["status", "--porcelain", "--", path.basename(page), "coverage.tsv", "img"]);
      if (dirty) console.warn("알림: 커밋하지 않은 수정이 있습니다. frozen_from(" + head + ")은 그 수정 전 커밋입니다. 페이지·그림을 먼저 커밋하는 것이 좋습니다.\n" + dirty);
    } catch (e) { /* git 밖 */ }
  }

  const refs = imageRefs(work), images = {}, missing = [];
  refs.forEach(src => {
    const p = path.join(DIR, src);
    if (fs.existsSync(p)) images[src] = sha1(p); else missing.push(src);
  });

  const rest = Object.assign({}, work);
  ["id", "label", "released", "frozen_from", "frozen_at", "images"].forEach(k => delete rest[k]);
  const bundle = Object.assign({ id, label, released, frozen_from: head, frozen_at: new Date().toISOString(), images }, rest);

  fs.mkdirSync(VDIR, { recursive: true });
  fs.writeFileSync(out, JSON.stringify(bundle, null, 1) + "\n");
  const cov = path.join(DIR, "coverage.tsv");
  if (fs.existsSync(cov)) fs.copyFileSync(cov, path.join(VDIR, id + ".coverage.tsv"));

  const entry = { id, label, released, file: "versions/" + id + ".json" };
  const list = readIndex();
  const old = list.find(v => v.id === id);
  if (note) entry.note = note; else if (old && old.note) entry.note = old.note;
  const next = list.filter(v => v.id !== id).concat([entry]);
  next.sort((a, b) => (a.released < b.released ? 1 : a.released > b.released ? -1 : -vcmp(a.id, b.id)));
  fs.writeFileSync(INDEX, JSON.stringify(next, null, 2) + "\n");

  console.log("굳힘: versions/" + id + ".json · 경우 " + bundle.cases.length + "개 · 그림 " + Object.keys(images).length + "장 지문 남김 · 캡처 예정 자리 " + missing.length + " · frozen_from " + (head || "(없음)"));
  console.log("버전 목록: " + next.map(v => v.id).join(", "));
  missing.forEach(x => console.warn("알림: 파일이 없는 그림(이 버전에서는 '캡처 예정'으로 보임): " + x));
  console.log("다음: versions/ 폴더와 이 버전이 가리키는 그림을 커밋하고, 페이지를 다시 게시하세요. 이 그림들은 이제 덮어쓰거나 지우지 않습니다.");
}

const argv = process.argv.slice(2);
const opts = { force: false, page: "" };
const pos = [];
for (let i = 0; i < argv.length; i++) {
  if (argv[i] === "--force") opts.force = true;
  else if (argv[i] === "--page") opts.page = argv[++i];
  else pos.push(argv[i]);
}
try {
  if (pos.length >= 3) freeze(pos[0], pos[1], pos[2], pos[3], opts);
  else {
    console.log("쓰는 법: node freeze.mjs <버전> \"<라벨>\" <출시일 YYYY-MM-DD> [\"메모\"] [--force] [--page <파일>]\n  예) node freeze.mjs 1.3 \"1.3 (15)\" 2026-04-02");
    process.exitCode = 2;
  }
} catch (e) {
  console.error("멈춤: " + e.message);
  process.exitCode = 1;
}
