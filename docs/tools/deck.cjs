const path = require("path");
const fs = require("fs");
const pptxgen = require(require.resolve("pptxgenjs", { paths: [process.cwd(), __dirname] }));

// Build: npm i pptxgenjs@3.12.0 in a scratch folder, then node deck.cjs out.pptx (DECK_AUTHOR sets the title slide name).
const DOCS = path.resolve(__dirname, "..");
const OUT = process.argv[2] || "ChapterLab_Defense.pptx";
const AUTHOR = process.env.DECK_AUTHOR || "";

const NAVY = "162C37", TEAL = "17665F", PANEL = "123F40", LIME = "D8E9AA", HI = "F4DC8A";
const INK = "162C37", MUTED = "4D6165", LINE = "DDDCD4", TINT = "EAF4EE", WHITE = "FFFFFF", CANVAS = "F7F5EF";
const HEAD = "Cambria", BODY = "Calibri";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.title = "ChapterLab defense";
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };

pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: WHITE },
  objects: [
    { text: { text: "ChapterLab · ITSD 85 Final Project Defense", options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontFace: BODY, fontSize: 10, color: "8A9A99" } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.6, h: 0.3, fontFace: BODY, fontSize: 10, color: "8A9A99", align: "right" },
});
pres.defineSlideMaster({ title: "DARK", background: { color: NAVY } });

const img = (f) => path.join(DOCS, f);
let n = 0;
function content(title, kicker) {
  const s = pres.addSlide({ masterName: "CONTENT" });
  if (kicker) s.addText(kicker.toUpperCase(), { x: 0.6, y: 0.35, w: 9, h: 0.3, fontFace: BODY, fontSize: 12, bold: true, color: TEAL, charSpacing: 2, margin: 0, isTextBox: true });
  s.addText(title, { x: 0.6, y: 0.65, w: 12.1, h: 0.8, fontFace: HEAD, fontSize: 32, bold: true, color: INK, margin: 0, isTextBox: true });
  return s;
}
function bullets(s, items, opt) {
  s.addText(
    items.map((t, i) => {
      const [b, rest] = Array.isArray(t) ? t : [null, t];
      const runs = [];
      if (b) runs.push({ text: b + " ", options: { bold: true, color: INK } });
      runs.push({ text: rest, options: { color: MUTED, bullet: { indent: 18 }, breakLine: i < items.length - 1, paraSpaceAfter: 10 } });
      if (b) { runs[0].options.bullet = { indent: 18 }; delete runs[1].options.bullet; }
      return runs;
    }).flat(),
    Object.assign({ fontFace: BODY, fontSize: 17, valign: "top", margin: 0, isTextBox: true }, opt)
  );
}
function stat(s, x, y, big, label, color = TEAL, w = 2.8) {
  s.addText(big, { x, y, w, h: 0.9, fontFace: HEAD, fontSize: 44, bold: true, color, margin: 0, isTextBox: true });
  s.addText(label, { x, y: y + 0.9, w, h: 0.6, fontFace: BODY, fontSize: 14, color: MUTED, margin: 0, valign: "top", isTextBox: true });
}
function card(s, x, y, w, h, fill = TINT) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.12 });
}
function shot(s, file, x, y, w, h, srcW, srcH) {
  // crop the top of a screenshot to the box ratio, keep a hairline frame
  const boxR = h / w, srcR = srcH / srcW;
  const opts = { path: img(file), x, y, w, h };
  if (srcR > boxR) opts.sizing = { type: "crop", w, h, x: 0, y: 0 };
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x - 0.04, y: y - 0.04, w: w + 0.08, h: h + 0.08, fill: { color: WHITE }, line: { color: LINE, width: 1 }, rectRadius: 0.06, shadow: { type: "outer", color: "000000", opacity: 0.12, blur: 8, offset: 2, angle: 90 } });
  if (srcR > boxR) {
    opts.w = w; opts.h = w * srcR; opts.sizing = { type: "crop", x: 0, y: 0, w, h };
  }
  s.addImage(opts);
}
function diagram(s, file, x, y, maxW, maxH) {
  const filePath = img(file);
  const view = fs.readFileSync(filePath, "utf8").match(/viewBox="([^"]+)"/)[1].split(/\s+/).map(Number);
  const ratio = view[3] / view[2];
  const w = Math.min(maxW, maxH / ratio), h = w * ratio;
  s.addImage({ path: filePath, x: x + (maxW - w) / 2, y: y + (maxH - h) / 2, w, h });
}

// 1 Title
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("ITSD 85 · FINAL PROJECT DEFENSE", { x: 0.8, y: 0.8, w: 8, h: 0.4, fontFace: BODY, fontSize: 14, bold: true, color: LIME, charSpacing: 3, margin: 0, isTextBox: true });
  s.addText("ChapterLab", { x: 0.8, y: 1.5, w: 8, h: 1.2, fontFace: HEAD, fontSize: 66, bold: true, color: WHITE, margin: 0, isTextBox: true });
  s.addText("Study packs from your own readings, where every question cites the paragraph it came from", { x: 0.8, y: 2.8, w: 6.6, h: 1.2, fontFace: BODY, fontSize: 22, color: "D6E2DF", margin: 0, valign: "top", isTextBox: true });
  s.addText([
    { text: AUTHOR || "Developer", options: { bold: true, color: WHITE, breakLine: true } },
    { text: "BSIT 4C · Team ChapterLab", options: { color: "B8C8C5", breakLine: true } },
    { text: "chapterlab.posinventory.space", options: { color: LIME } },
  ], { x: 0.8, y: 5.2, w: 6, h: 1.2, fontFace: BODY, fontSize: 16, margin: 0, valign: "top", paraSpaceAfter: 4, isTextBox: true });
  s.addImage({ path: img("screens/desktop-light-11-feedback.png"), x: 8.0, y: 1.0, w: 4.8, h: 4.8 * 1258 / 1280, sizing: { type: "crop", x: 0, y: 0, w: 4.8, h: 5.3 } });
  s.addNotes("Introduction, about 2 minutes together with the next two slides. Introduce yourself, the project name and the one rule behind it.");
}

// 2 Problem
{
  const s = content("Students need practice questions they can trust", "Introduction");
  card(s, 0.6, 1.8, 5.9, 2.4);
  s.addText([{ text: "Practice testing works", options: { bold: true, color: INK, fontSize: 20, breakLine: true } },
    { text: "Taking a test on material improves later recall more than reading it again, and spacing practice over days helps it last [1], [3].", options: { color: MUTED } }],
    { x: 0.9, y: 2.0, w: 5.3, h: 2.0, fontFace: BODY, fontSize: 16, valign: "top", margin: 0, paraSpaceAfter: 8, isTextBox: true });
  card(s, 6.85, 1.8, 5.9, 2.4, "FBF3D6");
  s.addText([{ text: "Chatbot quizzes are hard to trust", options: { bold: true, color: INK, fontSize: 20, breakLine: true } },
    { text: "A model can state things the reading does not support, and the student has no way to check an answer against the source.", options: { color: MUTED } }],
    { x: 7.15, y: 2.0, w: 5.3, h: 2.0, fontFace: BODY, fontSize: 16, valign: "top", margin: 0, paraSpaceAfter: 8, isTextBox: true });
  s.addText("Writing good questions takes time, and long readings such as handouts, slide decks and casebooks rarely come with practice that matches them.", { x: 0.6, y: 4.6, w: 12.1, h: 0.9, fontFace: BODY, fontSize: 18, color: INK, margin: 0, isTextBox: true });
  s.addText("Who it is for: college students who study from their own long readings.", { x: 0.6, y: 5.6, w: 12.1, h: 0.5, fontFace: BODY, fontSize: 16, italic: true, color: TEAL, margin: 0, isTextBox: true });
}

// 3 One rule
{
  const s = content("One rule: no citation, no question", "Our answer");
  bullets(s, [
    ["Cite.", "Every generated question names a numbered paragraph of the student's own reading."],
    ["Quote.", "It carries a quotation copied from that paragraph."],
    ["Verify.", "The server checks the quotation word for word before the pack is saved. Output that fails is rejected."],
    ["Show.", "Feedback highlights the quoted passage and opens it in the reader, so any answer can be checked in one step."],
  ], { x: 0.6, y: 1.8, w: 5.6, h: 4.6 });
  shot(s, "screens/desktop-light-11-feedback.png", 6.7, 1.7, 6.0, 4.9, 1280, 1258);
}

// 4 Workflow
{
  const s = content("From a reading to a timed exam", "What the student does");
  const steps = [["Import", "Notes, PDF, DOCX, scans, AI topic readings and CORE sources"], ["Generate", "5 to 20 cited questions in five selectable formats"], ["Practise", "Choice, true or false, identification, matching, sequencing"], ["Retry", "Adaptive practice targets missed and due items"], ["Review", "Tap-to-flip flashcards, mastery, bookmarks and 1-tap planner"], ["Exam", "Saved question bank or freshly generated mock exam"]];
  const w = 1.9, gap = 0.14;
  steps.forEach(([t, d], i) => {
    const x = 0.6 + i * (w + gap);
    card(s, x, 2.0, w, 2.6, i % 2 ? TINT : "E3EFE9");
    s.addShape(pres.shapes.OVAL, { x: x + 0.2, y: 2.2, w: 0.55, h: 0.55, fill: { color: TEAL }, line: { color: TEAL } });
    s.addText(String(i + 1), { x: x + 0.2, y: 2.2, w: 0.55, h: 0.55, fontFace: BODY, fontSize: 16, bold: true, color: WHITE, align: "center", valign: "middle", margin: 0, isTextBox: true });
    s.addText(t, { x: x + 0.2, y: 2.95, w: w - 0.35, h: 0.45, fontFace: HEAD, fontSize: 19, bold: true, color: INK, margin: 0, isTextBox: true });
    s.addText(d, { x: x + 0.2, y: 3.45, w: w - 0.35, h: 1.1, fontFace: BODY, fontSize: 13, color: MUTED, margin: 0, valign: "top", isTextBox: true });
  });
  s.addText("Grounded material Q&A, guide checklists, PDF export, student profile and account deletion, and optional focus tools support study routines.", { x: 0.6, y: 5.1, w: 12.1, h: 0.8, fontFace: BODY, fontSize: 17, color: INK, margin: 0, isTextBox: true });
}

// Final feature evidence
{
  const s = content("Personalised learning and study routines", "Final release");
  shot(s, "screens/desktop-light-learning-mastery.png", 0.6, 1.7, 5.85, 3.8, 1280, 1250);
  shot(s, "screens/desktop-light-study-break.png", 6.7, 1.7, 5.85, 3.8, 1280, 1250);
  s.addText("Learning Hub: mastery, adaptive practice, flashcards, bookmarks and study planner", { x: 0.6, y: 5.7, w: 5.85, h: 0.8, fontFace: BODY, fontSize: 16, bold: true, color: INK, margin: 0 });
  s.addText("Study Break: games, focus timer, optional music and background", { x: 6.7, y: 5.7, w: 5.85, h: 0.8, fontFace: BODY, fontSize: 16, bold: true, color: INK, margin: 0 });
}

// 5 Architecture
{
  const s = content("Client, REST API and database", "Architecture and design");
  diagram(s, "diagrams/architecture.svg", 0.6, 1.65, 12.1, 3.65);
  const y = 5.4, w = 3.85;
  [["React 19 + TypeScript", "Single page client typed from the OpenAPI document"], ["FastAPI · 70 operations", "REST API including health endpoint"], ["PostgreSQL · 15 tables", "SQLAlchemy models with Alembic migrations"]].forEach(([a, b], i) => {
    const x = 0.6 + i * (w + 0.275);
    card(s, x, y, w, 1.3);
    s.addText([{ text: a, options: { bold: true, color: INK, fontSize: 17, breakLine: true } }, { text: b, options: { color: MUTED, fontSize: 14 } }], { x: x + 0.25, y: y + 0.15, w: w - 0.5, h: 1.0, fontFace: BODY, margin: 0, valign: "top", isTextBox: true });
  });
}

// 6 Data model
{
  const s = content("Data model built around ownership", "Architecture and design");
  diagram(s, "diagrams/erd-overview.svg", 0.6, 1.6, 7.25, 4.7);
  s.addText("Core relationships; full 15-table ERD in the system documentation.", { x: 0.6, y: 6.36, w: 7.25, h: 0.36, fontFace: BODY, fontSize: 12, color: MUTED, italic: true, margin: 0 });
  bullets(s, [
    ["Owned rows.", "Every student query filters by owner in SQL. Another student's record returns 404, never 403."],
    ["Archive or delete.", "Lessons and packs can be archived, restored or permanently deleted while keeping attempt snapshots."],
    ["Snapshots.", "Attempt items copy the question, so later edits never change past results."],
    ["Traceability.", "A generation run row records provider, model, latency and outcome for every request."],
  ], { x: 8.1, y: 1.8, w: 4.6, h: 4.8, fontSize: 15 });
}

// 7 Live demo divider
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("LIVE DEMONSTRATION · 5 MIN", { x: 0.8, y: 0.8, w: 8, h: 0.4, fontFace: BODY, fontSize: 14, bold: true, color: LIME, charSpacing: 3, margin: 0, isTextBox: true });
  s.addText("chapterlab.posinventory.space", { x: 0.8, y: 1.4, w: 8.3, h: 1.0, fontFace: HEAD, fontSize: 36, bold: true, color: WHITE, margin: 0, isTextBox: true });
  const steps = ["Sign in as a student", "Create a lesson and import a PDF", "Generate a study pack for one part", "Answer, check feedback and open the cited passage", "Retry the missed question, then a short exam", "Sign in as admin: generation runs and reports"];
  steps.forEach((t, i) => {
    const y = 2.9 + i * 0.6;
    s.addShape(pres.shapes.OVAL, { x: 0.8, y, w: 0.42, h: 0.42, fill: { color: LIME }, line: { color: LIME } });
    s.addText(String(i + 1), { x: 0.8, y, w: 0.42, h: 0.42, fontFace: BODY, fontSize: 13, bold: true, color: NAVY, align: "center", valign: "middle", margin: 0, isTextBox: true });
    s.addText(t, { x: 1.45, y: y - 0.04, w: 6.5, h: 0.5, fontFace: BODY, fontSize: 18, color: WHITE, valign: "middle", margin: 0, isTextBox: true });
  });
  s.addText("Backup demo: the same workflow, recorded separately", { x: 0.8, y: 6.65, w: 7, h: 0.4, fontFace: BODY, fontSize: 13, italic: true, color: "B8C8C5", margin: 0, isTextBox: true });
  s.addImage({ path: img("screens/mobile-light-10-question.png"), x: 9.4, y: 0.9, w: 2.6, h: 2.6 * 2730 / 1082, sizing: { type: "crop", x: 0, y: 0, w: 2.6, h: 5.7 } });
  s.addNotes("Demo order follows the numbered list. If the network fails, play the backup video.");
}

// 8 Technology integration
{
  const s = content("Generative AI with a validation gate", "Technology integration");
  diagram(s, "diagrams/generation-overview.svg", 0.6, 1.6, 7.4, 5.05);
  bullets(s, [
    ["Laptop agent first.", "A Gemini CLI agent in a container on the host, handling up to 3 parallel requests with a 20 s queue wait."],
    ["API fallback.", "If the agent is busy or offline: Gemini 2.5 Flash, then Groq and OpenRouter."],
    ["Checks.", "Strict JSON schema, then every quotation must match its cited paragraph."],
    ["Logged.", "Every run is stored for the admin view; no provider output goes to the logs."],
  ], { x: 8.4, y: 1.7, w: 4.3, h: 5.0, fontSize: 15 });
}

// 9 Generation results
{
  const s = content("What the model produced", "Technology integration · evaluation");
  stat(s, 0.6, 1.8, "11 of 12", "requests gave a valid pack on the first provider (one timeout)");
  stat(s, 0.6, 3.5, "55 / 55", "saved questions carry a verbatim citation");
  stat(s, 0.6, 5.2, "10.1 s", "mean latency of a valid pack (SD 2.0 s)");
  s.addChart(pres.charts.BAR, [
    { name: "Before shuffle", labels: ["A", "B", "C", "D"], values: [0, 40, 56, 4] },
    { name: "After shuffle", labels: ["A", "B", "C", "D"], values: [29, 20, 22, 29] },
  ], {
    x: 4.2, y: 1.7, w: 8.5, h: 4.6, barDir: "col", barGapWidthPct: 60,
    chartColors: [ "EB6834", TEAL ], showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 12, dataLabelFormatCode: '0"%"',
    showLegend: true, legendPos: "t", legendFontSize: 13, legendFontFace: BODY,
    showTitle: true, title: "Position of the correct answer (% of 55 questions)", titleFontSize: 15, titleFontFace: BODY, titleColor: INK,
    catAxisLabelFontSize: 14, catAxisLabelColor: MUTED, valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, valAxisMaxVal: 70,
  });
  s.addText("Raw output put 56 % of keys in C and none in A. A seeded shuffle spreads them so that always picking one letter scores at most 29 %.", { x: 4.2, y: 6.35, w: 8.5, h: 0.55, fontFace: BODY, fontSize: 14, color: MUTED, margin: 0, isTextBox: true });
}

// 10 Security
{
  const s = content("Security built into every route", "Architecture and design");
  const items = [["Passwords", "Argon2id hashes, dummy hash on unknown email to keep timing even"], ["Sessions", "Server side, HttpOnly SameSite cookie, hashed token in the database"], ["CSRF", "Every write needs the session's CSRF header"], ["Rate limits", "Sign in attempts and generation per user per hour"], ["Ownership", "Filtered in SQL; another student's data is simply not found"], ["Headers", "HSTS, nosniff and frame denial at the proxy; no stack traces in errors"]];
  items.forEach(([a, b], i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = 0.6 + col * 4.1, y = 1.8 + row * 2.3;
    card(s, x, y, 3.85, 2.0);
    s.addText([{ text: a, options: { bold: true, color: INK, fontSize: 19, breakLine: true } }, { text: b, options: { color: MUTED, fontSize: 15 } }], { x: x + 0.3, y: y + 0.25, w: 3.25, h: 1.6, fontFace: BODY, margin: 0, valign: "top", paraSpaceAfter: 6, isTextBox: true });
  });
  s.addText("Mapped to the OWASP Top 10:2021 in the system documentation.", { x: 0.6, y: 6.45, w: 12, h: 0.4, fontFace: BODY, fontSize: 14, italic: true, color: TEAL, margin: 0, isTextBox: true });
}

// 11 DevOps
{
  const s = content("Every merge reaches production through the pipeline", "DevOps · 2 min");
  diagram(s, "diagrams/pipeline.svg", 0.6, 1.7, 12.1, 3.4);
  bullets(s, [
    ["CI.", "Lint, backend tests against a PostgreSQL service, a check that the generated API files are current, client build, Playwright and a smoke test of the full stack."],
    ["CD.", "On main, a self hosted runner rebuilds the Docker Compose stack and waits until /api/health reports the new commit."],
    ["Runtime & backups.", "Proxy, API, web and database containers over a Cloudflare tunnel, with admin backup restore (auto safety backup, session-safe) and scheduled auto-backups."],
  ], { x: 0.6, y: 5.25, w: 12.1, h: 1.6, fontSize: 15 });
}

// 12 Testing
{
  const s = content("Testing and evaluation", "Evaluation · 1 min");
  stat(s, 0.6, 1.9, "609", "passing backend test cases in 37 modules");
  stat(s, 3.7, 1.9, "92 %", "line coverage of the application package");
  stat(s, 6.8, 1.9, "70", "documented API operations in final contract");
  stat(s, 9.9, 1.9, "< 27 ms", "p95 response time of the read endpoints");
  card(s, 0.6, 4.1, 12.1, 2.3);
  s.addText([
    { text: "16 final targeted desktop and mobile checks passed; earlier full run: 65 passed, 11 skipped", options: { bold: true, color: INK, fontSize: 18, breakLine: true } },
    { text: "Checks cover baseline flows, assessment formats, personalised learning, interactive materials and health monitoring. Gemini judged 55 baseline multiple choice keys and citations acceptable; this was not a blind or human rating.", options: { color: MUTED, fontSize: 15, breakLine: true } },
    { text: "Testing so far is internal. A usability study with students is planned as future work.", options: { color: TEAL, italic: true, fontSize: 15 } },
  ], { x: 0.9, y: 4.3, w: 11.5, h: 2.0, fontFace: BODY, margin: 0, valign: "top", paraSpaceAfter: 8, isTextBox: true });
}

// 13 Close
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("CONCLUSION", { x: 0.8, y: 0.8, w: 8, h: 0.4, fontFace: BODY, fontSize: 14, bold: true, color: LIME, charSpacing: 3, margin: 0, isTextBox: true });
  s.addText("A strict citation check makes generated questions checkable", { x: 0.8, y: 1.4, w: 11.5, h: 1.5, fontFace: HEAD, fontSize: 38, bold: true, color: WHITE, margin: 0, valign: "top", isTextBox: true });
  s.addText([
    { text: "Limits: four excerpts, model based judging and internal testing only.", options: { breakLine: true } },
    { text: "Next: independent human rating of correctness and a usability study with students.", options: {} },
  ], { x: 0.8, y: 3.3, w: 11, h: 1.3, fontFace: BODY, fontSize: 20, color: "D6E2DF", margin: 0, valign: "top", paraSpaceAfter: 10, isTextBox: true });
  s.addText("Thank you. Questions?", { x: 0.8, y: 5.3, w: 8, h: 0.8, fontFace: HEAD, fontSize: 32, bold: true, color: LIME, margin: 0, isTextBox: true });
  s.addText("github.com/YajiHub/itsd85-final-bsit4c-chapterlab", { x: 0.8, y: 6.2, w: 10, h: 0.4, fontFace: BODY, fontSize: 15, color: "B8C8C5", margin: 0, isTextBox: true });
}

pres.writeFile({ fileName: OUT }).then((f) => console.log("wrote", f));
