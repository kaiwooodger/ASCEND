// Show the matching PDF on every rendered Markdown page.
(function () {
  const script = document.currentScript;
  if (!script) return;
  const siteRoot = new URL("../", script.src);
  const route = decodeURIComponent(window.location.pathname).slice(siteRoot.pathname.length).replace(/^\/+|\/+$/g, "");
  if (!route || route === "PDF_DOWNLOADS" || route === "records" || route.startsWith("pdf/") || route.startsWith("records/")) return;
  const source = route || "index";
  const pdf = new URL(`pdf/docs/${source}.pdf`, siteRoot);

  function addLink() {
    const heading = document.querySelector("article h1, .md-content__inner h1");
    if (!heading || document.querySelector(".ascend-pdf-download")) return;
    const link = document.createElement("a");
    link.className = "ascend-pdf-download";
    link.href = pdf.href;
    link.download = `${source.split("/").pop()}.pdf`;
    link.textContent = "Download this page as PDF";
    heading.insertAdjacentElement("afterend", link);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", addLink, { once: true });
  } else {
    addLink();
  }
  // Material's instant navigation can replace the article without reloading scripts.
  if (typeof document$ !== "undefined") document$.subscribe(addLink);
})();
