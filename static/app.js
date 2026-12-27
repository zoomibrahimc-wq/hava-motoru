(() => {
  "use strict";

  const STORAGE_KEY = "hava_motoru_konumlar_v1";
  const VIEW_KEY = "hava_motoru_aktif_gorunum";
  const SVG_NS = "http://www.w3.org/2000/svg";

  function readJsonScript(id, fallback) {
    const el = document.getElementById(id);
    if (!el || !el.textContent) return fallback;
    try {
      return JSON.parse(el.textContent);
    } catch (err) {
      return fallback;
    }
  }

  const VERI = readJsonScript("veriJson", {}) || {};
  const VARSAYILAN_KONUMLAR = readJsonScript("konumlarJson", []);
  const AKTIF_KONUM = {
    id: VERI.konum_id || "",
    ad: VERI.konum || "",
    lat: VERI.lat,
    lon: VERI.lon,
  };

  function svgEl(tag, attrs) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.entries(attrs).forEach(([k, v]) => {
        if (v !== undefined && v !== null) node.setAttribute(k, String(v));
      });
    }
    return node;
  }

  function domEl(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  /* ========================================================================
     Service Worker Registration
     ======================================================================== */
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    });
  }

  /* ========================================================================
     LocalStorage City Persistence
     ======================================================================== */
  function depoOku() {
    try {
      const ham = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      return {
        eklenenler: Array.isArray(ham.eklenenler) ? ham.eklenenler : [],
        silinenler: Array.isArray(ham.silinenler) ? ham.silinenler : [],
      };
    } catch (err) {
      return { eklenenler: [], silinenler: [] };
    }
  }

  function depoYaz(depo) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(depo));
    } catch (err) {}
  }

  function slugYap(metin) {
    const tr = {
      "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
      "Ç": "c", "Ğ": "g", "İ": "i", "Ö": "o", "Ş": "s", "Ü": "u",
    };
    return String(metin || "")
      .split("")
      .map((ch) => tr[ch] || ch)
      .join("")
      .toLowerCase()
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
  }

  function birlesikListe() {
    const depo = depoOku();
    const silinenSet = new Set(depo.silinenler);
    const liste = [];
    const gorulen = new Set();

    (Array.isArray(VARSAYILAN_KONUMLAR) ? VARSAYILAN_KONUMLAR : []).forEach((k) => {
      if (k && k.id && !silinenSet.has(k.id)) {
        liste.push({ ...k, ozel: false });
        gorulen.add(k.id);
      }
    });

    depo.eklenenler.forEach((k) => {
      if (k && k.id && k.ad && k.lat !== undefined && k.lon !== undefined && !gorulen.has(k.id)) {
        liste.push({ ...k, ozel: true });
        gorulen.add(k.id);
      }
    });

    if (AKTIF_KONUM.id && !gorulen.has(AKTIF_KONUM.id) && !silinenSet.has(AKTIF_KONUM.id)) {
      liste.push({ ...AKTIF_KONUM, ozel: true });
    }
    return liste;
  }

  function konumUrl(k, yenile) {
    const params = new URLSearchParams();
    if (k && k.id) params.set("konum", k.id);
    if (k && k.ozel && k.ad && k.lat !== undefined && k.lon !== undefined) {
      params.set("ad", k.ad);
      params.set("lat", String(k.lat));
      params.set("lon", String(k.lon));
    }
    if (yenile) params.set("yenile", "1");
    const hash = window.location.hash || "";
    return `/?${params.toString()}${hash}`;
  }

  const yenileBtn = document.getElementById("yenileBtn");
  if (yenileBtn) {
    yenileBtn.addEventListener("click", (ev) => {
      const liste = birlesikListe();
      const secilen = liste.find((k) => k.id === AKTIF_KONUM.id) || AKTIF_KONUM;
      if (secilen && secilen.id) {
        ev.preventDefault();
        window.location.href = konumUrl(secilen, true);
      }
    });
  }

  /* ========================================================================
     Tab Navigation (Desktop + Mobile Bottom Bar + Persistence + Lazy Radar)
     ======================================================================== */
  const allTabButtons = document.querySelectorAll(".tab-btn, .bnav-btn");
  const viewSections = document.querySelectorAll(".view-section");
  const radarFrame = document.getElementById("radarFrame");
  const radarPlaceholder = document.getElementById("radarPlaceholder");
  let radarLoaded = false;

  function loadRadar(overlay, product) {
    if (!radarFrame) return;
    if (overlay && product) {
      const lat = VERI.lat;
      const lon = VERI.lon;
      if (lat === undefined || lon === undefined || lat === null || lon === null) return;
      radarFrame.src = `https://embed.windy.com/embed2.html?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}&detailLat=${encodeURIComponent(lat)}&detailLon=${encodeURIComponent(lon)}&zoom=8&level=surface&overlay=${encodeURIComponent(overlay)}&product=${encodeURIComponent(product)}&menu=&message=true&marker=true&calendar=now&pressure=&type=map&location=coordinates&detail=&metricWind=km%2Fh&metricTemp=%C2%B0C&radarRange=-1`;
      radarLoaded = true;
    } else if (!radarLoaded) {
      const src = radarFrame.getAttribute("data-src");
      if (src) {
        radarFrame.src = src;
        radarLoaded = true;
      }
    }
  }

  if (radarFrame && radarPlaceholder) {
    radarFrame.addEventListener("load", () => {
      if (radarFrame.getAttribute("src")) {
        radarPlaceholder.hidden = true;
      }
    });
  }

  function gorunumAc(hedefId) {
    const hedef = document.getElementById(hedefId);
    if (!hedef) return;

    allTabButtons.forEach((btn) => {
      const isMatch = btn.getAttribute("data-view") === hedefId;
      btn.classList.toggle("active", isMatch);
      btn.setAttribute("aria-selected", isMatch ? "true" : "false");
    });

    viewSections.forEach((sec) => {
      sec.classList.toggle("active", sec.id === hedefId);
    });

    try {
      sessionStorage.setItem(VIEW_KEY, hedefId);
    } catch (err) {}

    if (window.location.hash !== `#${hedefId}`) {
      history.replaceState(null, "", `${window.location.pathname}${window.location.search}#${hedefId}`);
    }

    if (hedefId === "view-radar") {
      loadRadar();
    } else if (hedefId === "view-atmosfer") {
      requestAnimationFrame(drawUpperChart);
    } else if (hedefId === "view-genel") {
      requestAnimationFrame(drawHourlyChart);
    }
  }

  allTabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      gorunumAc(btn.getAttribute("data-view"));
    });
  });

  // Layer pills on Radar tab
  const layerPills = document.querySelectorAll(".layer-pill");
  layerPills.forEach((pill) => {
    pill.addEventListener("click", () => {
      layerPills.forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      loadRadar(pill.getAttribute("data-overlay"), pill.getAttribute("data-product"));
    });
  });

  // Restore active tab from hash or sessionStorage
  const hashView = (window.location.hash || "").replace(/^#/, "");
  let savedView = "";
  try {
    savedView = sessionStorage.getItem(VIEW_KEY) || "";
  } catch (err) {}

  if (hashView && document.getElementById(hashView)) {
    gorunumAc(hashView);
  } else if (savedView && document.getElementById(savedView)) {
    gorunumAc(savedView);
  }

  /* ========================================================================
     City Selector Modal / Sheet (XSS-safe DOM only, Debounce + Abort)
     ======================================================================== */
  const cityPickerBtn = document.getElementById("cityPickerBtn");
  const cityModal = document.getElementById("cityModal");
  const cityModalClose = document.getElementById("cityModalClose");
  const sehirInput = document.getElementById("sehirInput");
  const sehirForm = document.getElementById("sehirForm");
  const onizlemeKutu = document.getElementById("onizlemeKutu");
  const kayitliListe = document.getElementById("kayitliKonumListesi");
  const modalFoot = document.getElementById("modalFoot");
  const varsayilanBtn = document.getElementById("varsayilanBtn");

  let searchTimer = null;
  let searchController = null;

  function renderSavedCities() {
    if (!kayitliListe) return;
    const liste = birlesikListe();
    const frag = document.createDocumentFragment();

    if (!liste.length) {
      frag.appendChild(domEl("div", "suggest-empty", "Kayıtlı konum yok."));
    } else {
      liste.forEach((k) => {
        const isActive = k.id === AKTIF_KONUM.id;
        const row = domEl("div", isActive ? "saved-row is-active" : "saved-row");

        const goBtn = domEl("button", "saved-go");
        goBtn.type = "button";
        goBtn.appendChild(domEl("span", "saved-name", k.ad));
        if (isActive) {
          goBtn.appendChild(domEl("span", "saved-tag", "Aktif"));
        } else if (k.ozel) {
          goBtn.appendChild(domEl("span", "saved-tag muted-text", "Özel"));
        }
        goBtn.addEventListener("click", () => {
          window.location.href = konumUrl(k, false);
        });
        row.appendChild(goBtn);

        if (liste.length > 1) {
          const delBtn = domEl("button", "saved-del");
          delBtn.type = "button";
          delBtn.setAttribute("aria-label", `${k.ad} konumunu kaldır`);
          const xSvg = svgEl("svg", {
            width: "16",
            height: "16",
            viewBox: "0 0 24 24",
            fill: "none",
            stroke: "currentColor",
            "stroke-width": "2",
            "stroke-linecap": "round",
            "stroke-linejoin": "round",
          });
          xSvg.appendChild(svgEl("path", { d: "M18 6 6 18M6 6l12 12" }));
          delBtn.appendChild(xSvg);
          delBtn.addEventListener("click", () => {
            const depo = depoOku();
            depo.eklenenler = depo.eklenenler.filter((e) => e.id !== k.id);
            if (
              Array.isArray(VARSAYILAN_KONUMLAR) &&
              VARSAYILAN_KONUMLAR.some((v) => v.id === k.id) &&
              !depo.silinenler.includes(k.id)
            ) {
              depo.silinenler.push(k.id);
            }
            depoYaz(depo);
            if (isActive) {
              const kalan = birlesikListe().filter((item) => item.id !== k.id);
              if (kalan.length > 0) {
                window.location.href = konumUrl(kalan[0], false);
                return;
              }
            }
            renderSavedCities();
          });
          row.appendChild(delBtn);
        }

        frag.appendChild(row);
      });
    }

    kayitliListe.replaceChildren(frag);

    if (modalFoot) {
      const depo = depoOku();
      modalFoot.hidden = depo.silinenler.length === 0;
    }
  }

  function clearSuggestions() {
    if (!onizlemeKutu) return;
    onizlemeKutu.replaceChildren();
    onizlemeKutu.hidden = true;
  }

  function openCityModal() {
    if (!cityModal) return;
    renderSavedCities();
    clearSuggestions();
    cityModal.hidden = false;
    if (cityPickerBtn) cityPickerBtn.setAttribute("aria-expanded", "true");
    document.body.style.overflow = "hidden";
    if (sehirInput) {
      setTimeout(() => sehirInput.focus(), 40);
    }
  }

  function closeCityModal() {
    if (!cityModal || cityModal.hidden) return;
    cityModal.hidden = true;
    clearSuggestions();
    if (searchController) {
      searchController.abort();
      searchController = null;
    }
    document.body.style.overflow = "";
    if (cityPickerBtn) {
      cityPickerBtn.setAttribute("aria-expanded", "false");
      cityPickerBtn.focus();
    }
  }

  if (cityPickerBtn) cityPickerBtn.addEventListener("click", openCityModal);
  if (cityModalClose) cityModalClose.addEventListener("click", closeCityModal);
  if (cityModal) {
    cityModal.addEventListener("click", (ev) => {
      if (ev.target === cityModal) closeCityModal();
    });
  }
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && cityModal && !cityModal.hidden) {
      closeCityModal();
    }
  });

  if (varsayilanBtn) {
    varsayilanBtn.addEventListener("click", () => {
      const depo = depoOku();
      depo.silinenler = [];
      depoYaz(depo);
      window.location.href = "/";
    });
  }

  function ozelKonumKaydetVeGit(item) {
    const ad = String(item.ad || "").trim();
    const lat = Number(item.lat);
    const lon = Number(item.lon);
    if (!ad || Number.isNaN(lat) || Number.isNaN(lon)) return;

    const depo = depoOku();
    const id = slugYap(ad) || "konum";
    depo.silinenler = depo.silinenler.filter((x) => x !== id);

    const varsayilan = (Array.isArray(VARSAYILAN_KONUMLAR) ? VARSAYILAN_KONUMLAR : []).find(
      (v) => v.id === id || (v.ad && v.ad.toLowerCase() === ad.toLowerCase())
    );
    if (varsayilan) {
      depo.silinenler = depo.silinenler.filter((x) => x !== varsayilan.id);
      depoYaz(depo);
      window.location.href = konumUrl({ ...varsayilan, ozel: false }, false);
      return;
    }

    if (!depo.eklenenler.some((e) => e.id === id)) {
      depo.eklenenler.push({ id, ad, lat, lon });
    }
    depoYaz(depo);
    window.location.href = konumUrl({ id, ad, lat, lon, ozel: true }, false);
  }

  async function oneriGetir(metin) {
    const sorgu = String(metin || "").trim();
    if (sorgu.length < 2) {
      clearSuggestions();
      return;
    }
    if (searchController) searchController.abort();
    searchController = new AbortController();

    try {
      const yanit = await fetch(`/yer-oneri?q=${encodeURIComponent(sorgu)}`, {
        signal: searchController.signal,
      });
      if (!yanit.ok) {
        clearSuggestions();
        return;
      }
      const liste = await yanit.json();
      const frag = document.createDocumentFragment();

      if (!Array.isArray(liste) || !liste.length) {
        frag.appendChild(domEl("div", "suggest-empty", "Eşleşen konum bulunamadı"));
      } else {
        liste.forEach((item) => {
          const btn = domEl("button", "suggest-item");
          btn.type = "button";
          btn.setAttribute("role", "option");
          btn.appendChild(domEl("div", "suggest-title", item.ad || ""));
          if (item.alt_bilgi) {
            btn.appendChild(domEl("div", "suggest-sub", item.alt_bilgi));
          }
          btn.addEventListener("click", () => {
            clearSuggestions();
            ozelKonumKaydetVeGit(item);
          });
          frag.appendChild(btn);
        });
      }

      if (onizlemeKutu) {
        onizlemeKutu.replaceChildren(frag);
        onizlemeKutu.hidden = false;
      }
    } catch (err) {
      if (err && err.name !== "AbortError") clearSuggestions();
    }
  }

  if (sehirInput) {
    sehirInput.addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => oneriGetir(sehirInput.value), 350);
    });
  }

  if (sehirForm) {
    sehirForm.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const sorgu = sehirInput ? sehirInput.value.trim() : "";
      if (sorgu.length < 2) return;
      try {
        const yanit = await fetch(`/yer-oneri?q=${encodeURIComponent(sorgu)}`);
        const liste = await yanit.json();
        if (Array.isArray(liste) && liste.length > 0) {
          ozelKonumKaydetVeGit(liste[0]);
        } else if (onizlemeKutu) {
          onizlemeKutu.replaceChildren(domEl("div", "suggest-empty", "Eşleşen konum bulunamadı"));
          onizlemeKutu.hidden = false;
        }
      } catch (err) {}
    });
  }

  /* ========================================================================
     Tab 1: 7-Day / 15-Day Segmented Toggle & Expandable Rows
     ======================================================================== */
  const segBtns = document.querySelectorAll(".seg-btn[data-forecast]");
  const pane7 = document.getElementById("pane-7gun");
  const pane15 = document.getElementById("pane-15gun");
  const periodSub = document.getElementById("forecastPeriodSub");

  segBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = btn.getAttribute("data-forecast");
      segBtns.forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", active ? "true" : "false");
      });
      if (pane7) pane7.classList.toggle("active", mode === "7");
      if (pane15) pane15.classList.toggle("active", mode === "15");
      if (periodSub) {
        if (mode === "7") {
          const donem = (VERI.haftalik && VERI.haftalik.donem) || "";
          periodSub.textContent = `${donem} • Satıra dokunarak model ve topluluk detayını açın`;
        } else {
          const donem = (VERI.onbes_gun && VERI.onbes_gun.donem) || "";
          periodSub.textContent = `${donem} • Uzun vadeli günlük sıcaklık ve yağış eğilimi`;
        }
      }
    });
  });

  document.querySelectorAll("#forecast7List .fc-row").forEach((rowBtn) => {
    rowBtn.addEventListener("click", () => {
      const detailId = rowBtn.getAttribute("aria-controls");
      const detailEl = detailId ? document.getElementById(detailId) : null;
      if (!detailEl) return;
      const expanded = rowBtn.getAttribute("aria-expanded") === "true";
      rowBtn.setAttribute("aria-expanded", expanded ? "false" : "true");
      detailEl.hidden = expanded;
    });
  });

  /* ========================================================================
     Tab 1: Pure-SVG 24-Hour Temperature + Precipitation Chart
     ======================================================================== */
  function smoothPath(points) {
    if (!points.length) return "";
    if (points.length === 1) return `M ${points[0].x} ${points[0].y}`;
    let d = `M ${points[0].x.toFixed(1)} ${points[0].y.toFixed(1)}`;
    for (let i = 0; i < points.length - 1; i++) {
      const p0 = points[i === 0 ? i : i - 1];
      const p1 = points[i];
      const p2 = points[i + 1];
      const p3 = points[i + 2 < points.length ? i + 2 : i + 1];
      const cp1x = p1.x + (p2.x - p0.x) / 6;
      const cp1y = p1.y + (p2.y - p0.y) / 6;
      const cp2x = p2.x - (p3.x - p1.x) / 6;
      const cp2y = p2.y - (p3.y - p1.y) / 6;
      d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
    }
    return d;
  }

  function drawHourlyChart() {
    const svg = document.getElementById("hourlyChart");
    const wrap = document.getElementById("hourlyChartWrap");
    const tooltip = document.getElementById("hourlyTooltip");
    const data = Array.isArray(VERI.saatlik) ? VERI.saatlik : [];
    if (!svg || !wrap || data.length < 2) return;

    const width = Math.max(320, Math.round(wrap.clientWidth || 720));
    const height = width < 520 ? 185 : 215;
    const pad = { top: 24, right: 16, bottom: 28, left: 36 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.replaceChildren();

    const temps = data.map((d) => Number(d.sicaklik)).filter((n) => !Number.isNaN(n));
    if (!temps.length) return;
    const rawMin = Math.min(...temps);
    const rawMax = Math.max(...temps);
    const span = Math.max(2, rawMax - rawMin);
    const minT = Math.floor(rawMin - span * 0.22);
    const maxT = Math.ceil(rawMax + span * 0.25);
    const tRange = Math.max(1, maxT - minT);

    const rains = data.map((d) => Math.max(0, Number(d.yagis_mm) || 0));
    const maxRain = Math.max(2, ...rains);

    const defs = svgEl("defs");
    const grad = svgEl("linearGradient", { id: "tempAreaGrad", x1: "0", y1: "0", x2: "0", y2: "1" });
    grad.appendChild(svgEl("stop", { offset: "0%", "stop-color": "#38bdf8", "stop-opacity": "0.28" }));
    grad.appendChild(svgEl("stop", { offset: "100%", "stop-color": "#38bdf8", "stop-opacity": "0.0" }));
    defs.appendChild(grad);
    svg.appendChild(defs);

    // Grid lines
    const gridSteps = 3;
    for (let i = 0; i <= gridSteps; i++) {
      const val = minT + (tRange * i) / gridSteps;
      const y = pad.top + plotH - (plotH * i) / gridSteps;
      svg.appendChild(svgEl("line", {
        x1: pad.left,
        y1: y.toFixed(1),
        x2: width - pad.right,
        y2: y.toFixed(1),
        stroke: "rgba(148,163,184,0.12)",
        "stroke-dasharray": i === 0 ? "none" : "3 4",
      }));
      const lbl = svgEl("text", {
        x: pad.left - 8,
        y: (y + 4).toFixed(1),
        "text-anchor": "end",
        fill: "#8fa2bf",
        "font-size": "11",
        "font-family": "JetBrains Mono, monospace",
      });
      lbl.textContent = `${Math.round(val)}°`;
      svg.appendChild(lbl);
    }

    // Precipitation bars
    const barW = Math.max(4, Math.min(18, (plotW / data.length) * 0.56));
    data.forEach((d, idx) => {
      const x = pad.left + (plotW * idx) / (data.length - 1);
      const rainVal = Math.max(0, Number(d.yagis_mm) || 0);
      if (rainVal > 0) {
        const bh = Math.max(3, (rainVal / maxRain) * (plotH * 0.42));
        svg.appendChild(svgEl("rect", {
          x: (x - barW / 2).toFixed(1),
          y: (pad.top + plotH - bh).toFixed(1),
          width: barW.toFixed(1),
          height: bh.toFixed(1),
          rx: "2",
          fill: "rgba(96,165,250,0.42)",
        }));
      }
    });

    // Temperature points & smooth curve
    const points = data.map((d, idx) => {
      const x = pad.left + (plotW * idx) / (data.length - 1);
      const t = Number(d.sicaklik);
      const y = pad.top + plotH - ((t - minT) / tRange) * plotH;
      return { x, y, d, idx };
    });

    const lineD = smoothPath(points);
    const areaD = `${lineD} L ${points[points.length - 1].x.toFixed(1)} ${(pad.top + plotH).toFixed(1)} L ${points[0].x.toFixed(1)} ${(pad.top + plotH).toFixed(1)} Z`;

    svg.appendChild(svgEl("path", { d: areaD, fill: "url(#tempAreaGrad)" }));
    svg.appendChild(svgEl("path", {
      d: lineD,
      fill: "none",
      stroke: "#38bdf8",
      "stroke-width": "2.4",
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
    }));

    // X-axis labels
    const labelStep = width < 480 ? 4 : 3;
    points.forEach((p, idx) => {
      if (idx % labelStep === 0 || idx === points.length - 1) {
        const t = svgEl("text", {
          x: p.x.toFixed(1),
          y: height - 7,
          "text-anchor": idx === 0 ? "start" : idx === points.length - 1 ? "end" : "middle",
          fill: "#8fa2bf",
          "font-size": "11",
          "font-family": "JetBrains Mono, monospace",
        });
        t.textContent = p.d.saat || "";
        svg.appendChild(t);
      }
    });

    // Interactive crosshair + dot
    const hoverLine = svgEl("line", {
      y1: pad.top,
      y2: pad.top + plotH,
      stroke: "rgba(56,189,248,0.45)",
      "stroke-dasharray": "3 3",
      visibility: "hidden",
    });
    const hoverDot = svgEl("circle", {
      r: "4.5",
      fill: "#38bdf8",
      stroke: "#0b1220",
      "stroke-width": "2",
      visibility: "hidden",
    });
    svg.appendChild(hoverLine);
    svg.appendChild(hoverDot);

    const overlay = svgEl("rect", {
      x: pad.left,
      y: pad.top,
      width: plotW,
      height: plotH,
      fill: "transparent",
    });
    svg.appendChild(overlay);

    function showAt(clientX) {
      const rect = svg.getBoundingClientRect();
      const relX = ((clientX - rect.left) / rect.width) * width;
      let best = points[0];
      let bestDist = Infinity;
      points.forEach((p) => {
        const dist = Math.abs(p.x - relX);
        if (dist < bestDist) {
          bestDist = dist;
          best = p;
        }
      });

      hoverLine.setAttribute("x1", best.x.toFixed(1));
      hoverLine.setAttribute("x2", best.x.toFixed(1));
      hoverLine.setAttribute("visibility", "visible");
      hoverDot.setAttribute("cx", best.x.toFixed(1));
      hoverDot.setAttribute("cy", best.y.toFixed(1));
      hoverDot.setAttribute("visibility", "visible");

      if (tooltip) {
        const item = best.d;
        const head = domEl("div");
        head.appendChild(domEl("strong", "", `${item.saat || ""}  ${item.sicaklik}°C`));
        if (item.hissedilen !== null && item.hissedilen !== undefined) {
          head.appendChild(domEl("span", "tt-muted", `  (Hiss. ${item.hissedilen}°)`));
        }
        const sub = domEl("div", "tt-muted", `${item.durum || ""} • %${item.olay_yuzdesi ?? 0} • ${item.yagis_mm ?? 0} mm`);
        tooltip.replaceChildren(head, sub);
        tooltip.hidden = false;

        const pct = (best.x / width) * 100;
        const clamped = Math.max(14, Math.min(86, pct));
        tooltip.style.left = `${clamped}%`;
      }
    }

    function hideTooltip() {
      hoverLine.setAttribute("visibility", "hidden");
      hoverDot.setAttribute("visibility", "hidden");
      if (tooltip) tooltip.hidden = true;
    }

    overlay.addEventListener("pointermove", (ev) => showAt(ev.clientX));
    overlay.addEventListener("pointerdown", (ev) => showAt(ev.clientX));
    overlay.addEventListener("pointerleave", hideTooltip);
    wrap.addEventListener("pointerleave", hideTooltip);
  }

  /* ========================================================================
     Tab 2: Proportional Ensemble P10–P90 Bands
     ======================================================================== */
  function renderEnsembleBands() {
    const ens = VERI.ensemble_ozet;
    if (!ens || !ens.aktif || !Array.isArray(ens.gunler) || !ens.gunler.length) return;

    const vals = [];
    ens.gunler.forEach((g) => {
      ["min_p10", "min_p90", "max_p10", "max_p90", "min_ort", "max_ort"].forEach((k) => {
        const n = Number(g[k]);
        if (g[k] !== null && g[k] !== undefined && !Number.isNaN(n)) vals.push(n);
      });
    });
    if (!vals.length) return;

    const gMin = Math.min(...vals);
    const gMax = Math.max(...vals);
    const span = Math.max(1, gMax - gMin);
    const toPct = (v) => Math.max(0, Math.min(100, ((Number(v) - gMin) / span) * 100));

    document.querySelectorAll(".ens-band-wrap[data-ens-index]").forEach((wrap) => {
      const idx = Number(wrap.getAttribute("data-ens-index"));
      const g = ens.gunler[idx];
      const track = wrap.querySelector(".ens-band-track");
      if (!g || !track) return;

      const frag = document.createDocumentFragment();
      if (g.min_p10 !== null && g.min_p90 !== null) {
        const left = toPct(g.min_p10);
        const width = Math.max(2.5, toPct(g.min_p90) - left);
        const seg = domEl("div", "ens-seg ens-seg-min");
        seg.style.left = `${left.toFixed(1)}%`;
        seg.style.width = `${width.toFixed(1)}%`;
        frag.appendChild(seg);
      }
      if (g.max_p10 !== null && g.max_p90 !== null) {
        const left = toPct(g.max_p10);
        const width = Math.max(2.5, toPct(g.max_p90) - left);
        const seg = domEl("div", "ens-seg ens-seg-max");
        seg.style.left = `${left.toFixed(1)}%`;
        seg.style.width = `${width.toFixed(1)}%`;
        frag.appendChild(seg);
      }
      if (g.min_ort !== null && g.min_ort !== undefined) {
        const dot = domEl("div", "ens-dot ens-dot-min");
        dot.style.left = `${toPct(g.min_ort).toFixed(1)}%`;
        frag.appendChild(dot);
      }
      if (g.max_ort !== null && g.max_ort !== undefined) {
        const dot = domEl("div", "ens-dot ens-dot-max");
        dot.style.left = `${toPct(g.max_ort).toFixed(1)}%`;
        frag.appendChild(dot);
      }
      track.replaceChildren(frag);
    });
  }

  /* ========================================================================
     Tab 3: Interactive 48h Snow Line Altitude Gauge + 850 hPa SVG Chart
     ======================================================================== */
  const derin = VERI.derin_analiz || {};
  const steps48 = Array.isArray(derin.kar_siniri_48s) ? derin.kar_siniri_48s : [];
  const snowSlider = document.getElementById("snowSlider");
  let activeUpperIdx = 0;

  function computeCeiling() {
    const rakim = VERI.rakim_m ?? derin.rakim_m ?? 0;
    const values = [Number(rakim) || 0, 2000];
    steps48.forEach((s) => {
      if (s.donma_m !== null && s.donma_m !== undefined) values.push(Number(s.donma_m));
      if (s.kar_siniri_m !== null && s.kar_siniri_m !== undefined) values.push(Number(s.kar_siniri_m));
    });
    const maxVal = Math.max(...values);
    return Math.ceil((maxVal + 400) / 500) * 500;
  }

  const gaugeCeiling = steps48.length ? computeCeiling() : 3000;

  function initGaugeTicks() {
    const ticksEl = document.getElementById("gaugeTicks");
    if (!ticksEl) return;
    const frag = document.createDocumentFragment();
    const step = gaugeCeiling > 4000 ? 1000 : 500;
    for (let h = step; h < gaugeCeiling; h += step) {
      const tick = domEl("div", "gauge-tick");
      tick.style.bottom = `${(h / gaugeCeiling) * 100}%`;
      tick.appendChild(domEl("span", "", `${h} m`));
      frag.appendChild(tick);
    }
    ticksEl.replaceChildren(frag);
  }

  function clampPct(val) {
    return Math.max(2, Math.min(95, (val / gaugeCeiling) * 100));
  }

  function updateSnowStep(idx) {
    const step = steps48[idx];
    if (!step) return;
    activeUpperIdx = idx;

    const rakimRaw = VERI.rakim_m ?? derin.rakim_m;
    const rakim = rakimRaw !== null && rakimRaw !== undefined ? Number(rakimRaw) : null;
    const donma = step.donma_m !== null && step.donma_m !== undefined ? Number(step.donma_m) : null;
    const kar = step.kar_siniri_m !== null && step.kar_siniri_m !== undefined ? Number(step.kar_siniri_m) : null;

    const setText = (id, text) => {
      const el = document.getElementById(id);
      if (el) el.textContent = text;
    };

    const offsetLabel = step.saat_ofset ? `+${step.saat_ofset}s (${step.etiket})` : (step.etiket || "Şimdi");
    setText("snowOffsetLabel", offsetLabel);
    setText("snowStepTime", step.etiket || "Şimdi");
    setText("snowStepDurum", step.durum || "—");
    setText("readSnowLine", kar !== null ? `${kar} m` : "—");
    setText("readFreezeLevel", donma !== null ? `${donma} m` : "—");
    setText("readT850", step.t850_c !== null && step.t850_c !== undefined ? `${step.t850_c}°C` : "—");
    setText("readZ500", step.z500_dam !== null && step.z500_dam !== undefined ? `${step.z500_dam} dam` : "—");

    const badge = document.getElementById("snowStatusBadge");
    if (badge) {
      const sev = step.seviye || "bilinmiyor";
      badge.className = `status-badge status-${sev}`;
      badge.textContent = step.durum || "Bilinmiyor";
    }

    const markerFreeze = document.getElementById("markerFreeze");
    const markerSnow = document.getElementById("markerSnow");
    const markerLoc = document.getElementById("markerLoc");
    const zoneFreeze = document.getElementById("gaugeFreezeZone");
    const zoneMix = document.getElementById("gaugeMixZone");
    const zoneRain = document.getElementById("gaugeRainZone");

    if (markerFreeze) {
      if (donma !== null) {
        markerFreeze.style.bottom = `${clampPct(donma)}%`;
        markerFreeze.hidden = false;
        setText("markerFreezeLabel", `0°C: ${donma} m`);
      } else {
        markerFreeze.hidden = true;
      }
    }

    if (markerSnow) {
      if (kar !== null) {
        markerSnow.style.bottom = `${clampPct(kar)}%`;
        markerSnow.hidden = false;
        setText("markerSnowLabel", `Kar: ${kar} m`);
      } else {
        markerSnow.hidden = true;
      }
    }

    if (markerLoc) {
      if (rakim !== null) {
        markerLoc.style.bottom = `${clampPct(rakim)}%`;
        markerLoc.hidden = false;
        setText("markerLocLabel", `Konum: ${rakim} m`);
      } else {
        markerLoc.hidden = true;
      }
    }

    if (zoneFreeze) {
      if (donma !== null) {
        const fPct = clampPct(donma);
        zoneFreeze.style.height = `${Math.max(0, 100 - fPct)}%`;
        zoneFreeze.hidden = false;
      } else {
        zoneFreeze.hidden = true;
      }
    }
    if (zoneMix) {
      if (donma !== null && kar !== null) {
        const fPct = clampPct(donma);
        const kPct = clampPct(kar);
        zoneMix.style.bottom = `${kPct}%`;
        zoneMix.style.height = `${Math.max(0, fPct - kPct)}%`;
        zoneMix.hidden = false;
      } else {
        zoneMix.hidden = true;
      }
    }
    if (zoneRain) {
      if (kar !== null) {
        zoneRain.style.height = `${Math.max(0, clampPct(kar))}%`;
        zoneRain.hidden = false;
      } else {
        zoneRain.hidden = true;
      }
    }

    updateUpperActiveDot();
  }

  let upperDotEl = null;
  let upperPoints = [];

  function updateUpperActiveDot() {
    if (!upperDotEl || !upperPoints.length) return;
    const p = upperPoints.find((pt) => pt.idx === activeUpperIdx);
    if (p) {
      upperDotEl.setAttribute("cx", p.x.toFixed(1));
      upperDotEl.setAttribute("cy", p.y.toFixed(1));
      upperDotEl.setAttribute("visibility", "visible");
    }
  }

  function drawUpperChart() {
    const svg = document.getElementById("chart850");
    const wrap = document.getElementById("upperChartWrap");
    const tooltip = document.getElementById("upperTooltip");
    if (!svg || !wrap || steps48.length < 2) return;

    const valid = steps48
      .map((s, idx) => ({ s, idx, t: s.t850_c !== null && s.t850_c !== undefined ? Number(s.t850_c) : NaN }))
      .filter((item) => !Number.isNaN(item.t));
    if (valid.length < 2) return;

    const width = Math.max(320, Math.round(wrap.clientWidth || 720));
    const height = width < 520 ? 195 : 225;
    const pad = { top: 22, right: 20, bottom: 30, left: 40 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.replaceChildren();

    const temps = valid.map((v) => v.t);
    const minT = Math.floor(Math.min(-7, ...temps) - 2);
    const maxT = Math.ceil(Math.max(3, ...temps) + 2);
    const tRange = Math.max(1, maxT - minT);
    const toY = (t) => pad.top + plotH - ((t - minT) / tRange) * plotH;

    // Reference lines: 0°C and -5°C
    [
      { temp: 0, label: "0°C", color: "rgba(251,191,36,0.55)" },
      { temp: -5, label: "-5°C", color: "rgba(56,189,248,0.6)" },
    ].forEach((ref) => {
      if (ref.temp < minT || ref.temp > maxT) return;
      const y = toY(ref.temp);
      svg.appendChild(svgEl("line", {
        x1: pad.left,
        y1: y.toFixed(1),
        x2: width - pad.right,
        y2: y.toFixed(1),
        stroke: ref.color,
        "stroke-dasharray": "5 4",
        "stroke-width": "1.2",
      }));
      const txt = svgEl("text", {
        x: width - pad.right,
        y: (y - 5).toFixed(1),
        "text-anchor": "end",
        fill: ref.color,
        "font-size": "10.5",
        "font-family": "JetBrains Mono, monospace",
        "font-weight": "600",
      });
      txt.textContent = ref.label;
      svg.appendChild(txt);
    });

    // Subtle Y ticks
    [minT, Math.round((minT + maxT) / 2), maxT].forEach((val) => {
      const y = toY(val);
      const txt = svgEl("text", {
        x: pad.left - 8,
        y: (y + 4).toFixed(1),
        "text-anchor": "end",
        fill: "#8fa2bf",
        "font-size": "11",
        "font-family": "JetBrains Mono, monospace",
      });
      txt.textContent = `${val}°`;
      svg.appendChild(txt);
    });

    upperPoints = valid.map((v) => ({
      x: pad.left + (plotW * v.idx) / (steps48.length - 1),
      y: toY(v.t),
      s: v.s,
      idx: v.idx,
    }));

    const lineD = smoothPath(upperPoints);
    const defs = svgEl("defs");
    const grad = svgEl("linearGradient", { id: "grad850", x1: "0", y1: "0", x2: "0", y2: "1" });
    grad.appendChild(svgEl("stop", { offset: "0%", "stop-color": "#60a5fa", "stop-opacity": "0.24" }));
    grad.appendChild(svgEl("stop", { offset: "100%", "stop-color": "#60a5fa", "stop-opacity": "0.0" }));
    defs.appendChild(grad);
    svg.appendChild(defs);

    const last = upperPoints[upperPoints.length - 1];
    const first = upperPoints[0];
    const areaD = `${lineD} L ${last.x.toFixed(1)} ${(pad.top + plotH).toFixed(1)} L ${first.x.toFixed(1)} ${(pad.top + plotH).toFixed(1)} Z`;
    svg.appendChild(svgEl("path", { d: areaD, fill: "url(#grad850)" }));
    svg.appendChild(svgEl("path", {
      d: lineD,
      fill: "none",
      stroke: "#60a5fa",
      "stroke-width": "2.4",
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
    }));

    // X-axis labels
    const labelStep = width < 480 ? 4 : 3;
    upperPoints.forEach((p, i) => {
      if (i % labelStep === 0 || i === upperPoints.length - 1) {
        const lbl = svgEl("text", {
          x: p.x.toFixed(1),
          y: height - 8,
          "text-anchor": i === 0 ? "start" : i === upperPoints.length - 1 ? "end" : "middle",
          fill: "#8fa2bf",
          "font-size": "11",
          "font-family": "JetBrains Mono, monospace",
        });
        lbl.textContent = p.s.saat_ofset ? `+${p.s.saat_ofset}s` : "Şimdi";
        svg.appendChild(lbl);
      }
    });

    upperDotEl = svgEl("circle", {
      r: "5.5",
      fill: "#38bdf8",
      stroke: "#0b1220",
      "stroke-width": "2",
      visibility: "hidden",
    });
    svg.appendChild(upperDotEl);
    updateUpperActiveDot();

    const overlay = svgEl("rect", {
      x: pad.left,
      y: pad.top,
      width: plotW,
      height: plotH,
      fill: "transparent",
    });
    svg.appendChild(overlay);

    function showUpperAt(clientX) {
      const rect = svg.getBoundingClientRect();
      const relX = ((clientX - rect.left) / rect.width) * width;
      let best = upperPoints[0];
      let bestDist = Infinity;
      upperPoints.forEach((p) => {
        const dist = Math.abs(p.x - relX);
        if (dist < bestDist) {
          bestDist = dist;
          best = p;
        }
      });

      if (snowSlider) snowSlider.value = String(best.idx);
      updateSnowStep(best.idx);

      if (tooltip) {
        const s = best.s;
        const head = domEl("div");
        head.appendChild(domEl("strong", "", `${s.etiket || ""}  ${s.t850_c}°C`));
        const parts = [];
        if (s.z500_dam !== null && s.z500_dam !== undefined) parts.push(`500 hPa: ${s.z500_dam} dam`);
        if (s.kar_siniri_m !== null && s.kar_siniri_m !== undefined) parts.push(`Kar: ${s.kar_siniri_m} m`);
        const sub = domEl("div", "tt-muted", parts.join(" • "));
        tooltip.replaceChildren(head, sub);
        tooltip.hidden = false;
        tooltip.style.left = `${Math.max(14, Math.min(86, (best.x / width) * 100))}%`;
      }
    }

    overlay.addEventListener("pointermove", (ev) => showUpperAt(ev.clientX));
    overlay.addEventListener("pointerdown", (ev) => showUpperAt(ev.clientX));
    wrap.addEventListener("pointerleave", () => {
      if (tooltip) tooltip.hidden = true;
    });
  }

  if (steps48.length) {
    initGaugeTicks();
    updateSnowStep(0);
    if (snowSlider) {
      snowSlider.addEventListener("input", () => {
        updateSnowStep(Number(snowSlider.value));
      });
    }
  }

  /* ========================================================================
     Initial Render & Resize Handling
     ======================================================================== */
  drawHourlyChart();
  renderEnsembleBands();
  drawUpperChart();

  // GPS "Konumumu Kullan" button inside City Modal
  const gpsBtn = document.getElementById("gpsKonumBtn");
  const gpsStatus = document.getElementById("gpsStatus");
  if (gpsBtn) {
    gpsBtn.addEventListener("click", () => {
      if (!navigator.geolocation) {
        if (gpsStatus) gpsStatus.textContent = "Tarayıcınız konum özelliğini desteklemiyor.";
        return;
      }
      gpsBtn.disabled = true;
      if (gpsStatus) gpsStatus.textContent = "Konum alınıyor…";
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const lat = pos.coords.latitude.toFixed(4);
          const lon = pos.coords.longitude.toFixed(4);
          const hash = window.location.hash || "";
          window.location.href = `/?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}${hash}`;
        },
        (err) => {
          gpsBtn.disabled = false;
          if (!gpsStatus) return;
          if (err && err.code === 1) {
            gpsStatus.textContent = "Konum izni reddedildi.";
          } else {
            gpsStatus.textContent = "Konum alınamadı, lütfen tekrar deneyin.";
          }
        },
        { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 }
      );
    });
  }

  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      drawHourlyChart();
      drawUpperChart();
    }, 120);
  });
})();
