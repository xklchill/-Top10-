const STORE_KEY = "jinre.selectedSources.v1";

const whenEl = document.getElementById("when");
const selCount = document.getElementById("selCount");
const crawlBtn = document.getElementById("crawl");
const chips = document.getElementById("chips");
const dirty = document.getElementById("dirty");
const resultsEl = document.getElementById("results");
const statusEl = document.getElementById("status");
const overlay = document.getElementById("overlay");
const panel = document.getElementById("panel");

let sources = [];
let selected = new Set();
let crawledSelection = null;
let lastPayload = null;
let loading = false;
let globalError = null;
let abortController = null;
let crawlSeq = 0;
let detailSeq = 0;
let lastFocus = null;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function setStatus(text) {
  statusEl.textContent = text;
}

function readStored() {
  try {
    const raw = localStorage.getItem(STORE_KEY);
    if (raw == null) return null;
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return null;
    return parsed.filter((item) => typeof item === "string");
  } catch {
    return null;
  }
}

function writeStored(ids) {
  try {
    localStorage.setItem(STORE_KEY, JSON.stringify(ids));
    localStorage.removeItem("jinre.results");
    localStorage.removeItem("jinre.payload");
  } catch {
    // 隐私模式可能写不进本地存储。这一页里的勾选仍然有效。
  }
}

function selectedIds() {
  return sources.filter((source) => selected.has(source.id)).map((source) => source.id);
}

function safeUrl(value) {
  try {
    const url = new URL(value);
    if (url.protocol === "http:" || url.protocol === "https:") return url.href;
  } catch {
    return null;
  }
  return null;
}

function formatClock(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("zh-CN", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZone: "Asia/Shanghai",
  }).format(date);
}

function renderWhen() {
  const today = new Intl.DateTimeFormat("zh-CN", {
    dateStyle: "full",
    timeZone: "Asia/Shanghai",
  }).format(new Date());
  const batch = lastPayload && lastPayload.crawled_at ? ` · 本次抓取 ${formatClock(lastPayload.crawled_at)}` : "";
  whenEl.textContent = today + batch;
}

function updateCount() {
  selCount.textContent = sources.length ? `已选 ${selected.size} / ${sources.length}` : "";
  crawlBtn.disabled = loading || selected.size === 0;
}

function updateDirty() {
  if (!crawledSelection) {
    dirty.hidden = true;
    return;
  }
  const added = [...selected].filter((id) => !crawledSelection.has(id));
  if (!added.length) {
    dirty.hidden = true;
    return;
  }
  const names = added
    .map((id) => sources.find((source) => source.id === id))
    .filter(Boolean)
    .map((source) => source.name);
  dirty.hidden = false;
  dirty.textContent = `「${names.join("、")}」刚被勾上，列表里还没有它们。点「重新爬取」会清空并重新抓取。`;
}

function syncChips() {
  const buttons = chips.querySelectorAll(".chip");
  buttons.forEach((button, index) => {
    const source = sources[index];
    if (!source) return;
    button.setAttribute("aria-pressed", selected.has(source.id) ? "true" : "false");
  });
}

function renderChips() {
  chips.replaceChildren();
  sources.forEach((source) => {
    const button = el("button", "chip");
    button.type = "button";
    button.title = source.blurb;
    button.setAttribute("aria-pressed", selected.has(source.id) ? "true" : "false");
    const pip = el("span", "pip");
    pip.style.background = source.accent;
    pip.setAttribute("aria-hidden", "true");
    button.append(pip, document.createTextNode(source.name));
    button.addEventListener("click", () => {
      if (selected.has(source.id)) selected.delete(source.id);
      else selected.add(source.id);
      writeStored(selectedIds());
      syncChips();
      updateCount();
      updateDirty();
      render();
    });
    chips.append(button);
  });
}

function metaLine(item) {
  const bits = [];
  if (item.category) bits.push(item.category);
  if (item.author) bits.push(item.author);
  if (item.time) bits.push(item.time);
  return bits.join(" · ");
}

function renderItem(result, item) {
  const button = el("button", "item");
  button.type = "button";
  const rank = el("span", "rank", String(item.rank).padStart(2, "0"));
  const body = el("span", "body");
  const title = el("span", "title", item.title);
  body.append(title);
  const metaText = metaLine(item);
  if (item.tag || metaText) {
    const meta = el("span", "meta");
    if (item.tag) meta.append(el("span", "tag", item.tag));
    if (metaText) meta.append(document.createTextNode(metaText));
    body.append(meta);
  }
  if (item.summary) body.append(el("span", "summary", item.summary));
  button.append(rank, body);
  if (item.heat) button.append(el("span", "heat", item.heat));
  const view = {
    ...item,
    sourceId: result.id,
    sourceName: result.name,
    accent: sources.find((source) => source.id === result.id)?.accent || "#1d1a16",
  };
  button.addEventListener("click", () => openDetail(view, button));
  return button;
}

function renderResults() {
  resultsEl.replaceChildren();
  if (loading) {
    const box = el("div", "loading");
    box.append(el("p", "loading-kicker", "正在清空上一轮结果"));
    box.append(el("h2", null, "重新抓取中"));
    const names = sources.filter((source) => selected.has(source.id)).map((source) => source.name);
    const list = el("ul", "loading-list");
    names.forEach((name) => list.append(el("li", null, name)));
    box.append(list);
    const bar = el("div", "bar");
    bar.append(el("span"));
    box.append(bar);
    resultsEl.append(box);
    return;
  }

  if (globalError) {
    const box = el("div", "global-error");
    box.append(el("h2", null, "这次没抓成"));
    box.append(el("p", null, globalError));
    resultsEl.append(box);
    return;
  }

  if (!lastPayload) {
    const box = el("div", "empty");
    box.append(el("h2", null, selected.size ? "准备抓取" : "先选来源"));
    box.append(el("p", null, selected.size
      ? "点「重新爬取」，按当前勾选抓一份新的前十。"
      : "勾上想看的站点，再点「重新爬取」。打开页面时会自动抓你上次留下的勾选。"));
    resultsEl.append(box);
    return;
  }

  const visible = lastPayload.results.filter((result) => selected.has(result.id));
  const failed = visible.filter((result) => !result.ok).length;
  const okCount = visible.length - failed;
  const lead = el("p", "lead", `这一轮 ${okCount} 个来源有结果${failed ? `，${failed} 个失败` : ""}。点一条看详情。`);
  resultsEl.append(lead);

  if (!visible.length) {
    const box = el("div", "empty");
    box.append(el("h2", null, "当前勾选还没有结果"));
    box.append(el("p", null, "点「重新爬取」按现在的来源再抓一次。"));
    resultsEl.append(box);
    return;
  }

  visible.forEach((result) => {
    const block = el("section", result.ok ? "block" : "block block-bad");
    const head = el("div", "block-head");
    const accent = sources.find((source) => source.id === result.id)?.accent || "#1d1a16";
    const pip = el("span", "pip");
    pip.style.background = accent;
    head.append(pip);
    head.append(el("h2", null, result.name));
    head.append(el("span", "count", result.ok ? `${result.items.length} 条` : "失败"));
    block.append(head);
    if (!result.ok) {
      block.append(el("p", "fail", result.error || "这个来源没有抓到。"));
      block.append(el("p", "fail-note", "其他来源不受影响。可以稍后再点「重新爬取」。"));
    } else {
      const list = el("ol", "items");
      result.items.forEach((item) => {
        const li = el("li");
        li.append(renderItem(result, item));
        list.append(li);
      });
      block.append(list);
    }
    resultsEl.append(block);
  });
}

function render() {
  renderWhen();
  updateCount();
  updateDirty();
  renderResults();
  if (!loading && lastPayload && !globalError) {
    const visible = lastPayload.results.filter((result) => selected.has(result.id));
    const failed = visible.filter((result) => !result.ok).length;
    const okCount = visible.length - failed;
    setStatus(`当前显示 ${okCount} 个来源${failed ? `，${failed} 个失败` : ""}。`);
  }
}

function fillDetail(item, extra) {
  panel.replaceChildren();
  const top = el("div", "panel-top");
  const sourceLine = el("p", "panel-source");
  const pip = el("span", "pip");
  pip.style.background = item.accent;
  sourceLine.append(pip, document.createTextNode(`${item.sourceName} · 第 ${item.rank} 名`));
  const close = el("button", "close", "关闭");
  close.type = "button";
  close.setAttribute("aria-label", "关闭详情");
  close.addEventListener("click", closeDetail);
  top.append(sourceLine, close);

  const title = el("h2", "detail-title", item.title);
  title.id = "detailTitle";
  panel.append(top, title);

  const bits = [];
  if (item.heat) bits.push(item.heat);
  const metaText = metaLine(item);
  if (item.tag) bits.push(item.tag);
  if (metaText) bits.push(metaText);
  if (bits.length) panel.append(el("p", "detail-meta", bits.join(" · ")));

  if (extra && extra.loading) {
    panel.append(el("p", "note", "正在补全正文…"));
  } else if (item.content) {
    item.content.split(/\n+/).forEach((line) => {
      const text = line.trim();
      if (text) panel.append(el("p", "prose", text));
    });
  } else if (item.summary) {
    panel.append(el("p", "prose", item.summary));
  }

  if (extra && extra.error) {
    panel.append(el("p", "note", extra.error));
  } else if (!extra?.loading && !item.content && !item.summary) {
    panel.append(el("p", "note", item.thin_reason || "这个来源只提供标题和原文链接。"));
  } else if (!extra?.loading && item.thin && item.thin_reason) {
    panel.append(el("p", "note", item.thin_reason));
  } else if (!extra?.loading && item.sourceId === "zhihu" && item.content && item.content.endsWith("…")) {
    panel.append(el("p", "note", "摘要来自知乎热榜接口，可能不完整。完整讨论请打开原文。"));
  }

  const links = el("div", "links");
  const href = safeUrl(item.url);
  if (href) {
    const go = el("a", "go", "打开原文");
    go.href = href;
    go.target = "_blank";
    go.rel = "noopener noreferrer";
    links.append(go);
  }
  const discuss = safeUrl(item.discuss_url);
  if (discuss) {
    const talk = el("a", "talk", "查看讨论");
    talk.href = discuss;
    talk.target = "_blank";
    talk.rel = "noopener noreferrer";
    links.append(talk);
  }
  if (links.childNodes.length) panel.append(links);
}

function openDetail(item, trigger) {
  const seq = ++detailSeq;
  lastFocus = trigger;
  document.querySelectorAll(".item[aria-current='true']").forEach((node) => node.removeAttribute("aria-current"));
  trigger.setAttribute("aria-current", "true");
  panel.hidden = false;
  overlay.hidden = false;
  panel.setAttribute("aria-hidden", "false");
  document.body.classList.add("lock");
  const needsBody = item.sourceId === "thepaper" && !item.content;
  fillDetail(item, { loading: needsBody });
  panel.focus();
  if (!needsBody) return;

  fetch(`/api/detail?source=thepaper&id=${encodeURIComponent(item.id)}`, { cache: "no-store" })
    .then(async (response) => {
      const data = await response.json().catch(() => null);
      if (seq !== detailSeq) return;
      if (!response.ok || !data || data.ok === false) {
        const message = (data && (data.error || data.detail)) || "正文暂时没有取到。可以打开原文。";
        fillDetail(item, { error: message });
        return;
      }
      const merged = { ...item };
      if (data.author) merged.author = data.author;
      if (data.time) merged.time = data.time;
      if (data.summary) merged.summary = data.summary;
      if (data.content) merged.content = data.content;
      fillDetail(merged, {});
    })
    .catch(() => {
      if (seq !== detailSeq) return;
      fillDetail(item, { error: "正文暂时没有取到。可以打开原文。" });
    });
}

function closeDetail() {
  if (panel.hidden) return;
  detailSeq += 1;
  panel.hidden = true;
  overlay.hidden = true;
  panel.setAttribute("aria-hidden", "true");
  document.body.classList.remove("lock");
  document.querySelectorAll(".item[aria-current='true']").forEach((node) => node.removeAttribute("aria-current"));
  if (lastFocus && typeof lastFocus.focus === "function") lastFocus.focus();
}

async function crawl() {
  const ids = selectedIds();
  if (!ids.length) {
    lastPayload = null;
    loading = false;
    globalError = null;
    crawledSelection = new Set();
    render();
    return;
  }
  const seq = ++crawlSeq;
  if (abortController) abortController.abort();
  abortController = new AbortController();
  loading = true;
  globalError = null;
  lastPayload = null;
  crawledSelection = new Set(ids);
  closeDetail();
  render();
  setStatus("正在清空上一轮结果，并重新抓取。");
  try {
    const response = await fetch("/api/crawl", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source_ids: ids }),
      cache: "no-store",
      signal: abortController.signal,
    });
    if (seq !== crawlSeq) return;
    if (!response.ok) throw new Error("status");
    lastPayload = await response.json();
  } catch (error) {
    if (error.name === "AbortError" || seq !== crawlSeq) return;
    globalError = "没能连上本地服务，或抓取中途中断。确认程序还在运行，然后重试。";
    setStatus(globalError);
  } finally {
    if (seq === crawlSeq) {
      loading = false;
      render();
    }
  }
}

document.getElementById("selectAll").addEventListener("click", () => {
  selected = new Set(sources.map((source) => source.id));
  writeStored(selectedIds());
  syncChips();
  updateCount();
  updateDirty();
  render();
});

document.getElementById("selectNone").addEventListener("click", () => {
  selected = new Set();
  writeStored([]);
  syncChips();
  updateCount();
  updateDirty();
  render();
});

crawlBtn.addEventListener("click", crawl);
overlay.addEventListener("click", closeDetail);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeDetail();
});

async function boot() {
  renderWhen();
  try {
    const response = await fetch("/api/sources", { cache: "no-store" });
    if (!response.ok) throw new Error("sources");
    sources = await response.json();
  } catch {
    chips.append(el("p", "fail", "来源列表没有加载出来。请确认本机服务已启动，然后刷新页面。"));
    return;
  }
  const stored = readStored();
  const known = new Set(sources.map((source) => source.id));
  selected = stored == null ? new Set(known) : new Set(stored.filter((id) => known.has(id)));
  renderChips();
  updateCount();
  if (selected.size) crawl();
  else render();
}

boot();
