/* ============================================================
   Database Jurnal Indonesia — interaksi front-end
   ============================================================ */
(function () {
  "use strict";

  /* ---------- CSRF: sisipkan token ke setiap fetch tulis ---------- */
  // Baca cookie csrftoken lalu tambahkan header X-CSRF-Token untuk method
  // non-GET (POST/PUT/PATCH/DELETE). Server mencocokkan cookie vs header.
  const csrfToken = (document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/) || [])[1];
  const _fetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    init = init || {};
    const method = (init.method || "GET").toUpperCase();
    if (csrfToken && method !== "GET" && method !== "HEAD") {
      const headers = new Headers(init.headers || {});
      headers.set("X-CSRF-Token", csrfToken);
      init.headers = headers;
    }
    return _fetch(input, init);
  };

  /* ---------- Pencarian publik ---------- */
  // Pencarian live; Enter tidak boleh submit/reload (pengganti onsubmit inline, CSP).
  const searchForm = document.getElementById("searchForm");
  if (searchForm) searchForm.addEventListener("submit", (e) => e.preventDefault());

  const results = document.getElementById("results");
  if (results) {
    const endpoint = results.dataset.endpoint;
    const q = document.getElementById("q");
    const sinta = document.getElementById("sinta");
    const bidang = document.getElementById("bidang");
    const fee = document.getElementById("fee");
    let page = 1;
    let timer = null;

    async function load() {
      const params = new URLSearchParams();
      if (q.value.trim()) params.set("q", q.value.trim());
      if (sinta.value) params.set("sinta", sinta.value);
      if (bidang.value) params.set("bidang", bidang.value);
      if (fee.value) params.set("fee", fee.value);
      params.set("page", page);
      results.setAttribute("aria-busy", "true");
      try {
        const res = await fetch(`${endpoint}?${params}`);
        results.innerHTML = await res.text();
      } catch (e) {
        results.innerHTML = '<div class="empty-state">Gagal memuat data. Coba lagi.</div>';
      }
      results.removeAttribute("aria-busy");
    }

    function reload() { page = 1; load(); }
    function debounced() { clearTimeout(timer); timer = setTimeout(reload, 300); }

    q.addEventListener("input", debounced);
    [sinta, bidang, fee].forEach((el) => el.addEventListener("change", reload));

    // Chip "Populer" → set filter bidang (klik ulang untuk toggle mati).
    document.querySelectorAll(".js-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const val = chip.dataset.bidang;
        const active = bidang.value === val;
        bidang.value = active ? "" : val;
        document.querySelectorAll(".js-chip").forEach((c) => c.classList.remove("is-active"));
        if (!active) chip.classList.add("is-active");
        reload();
      });
    });

    // Pagination (event delegation — tombol dirender ulang tiap load).
    results.addEventListener("click", (e) => {
      const btn = e.target.closest(".js-page");
      if (!btn || btn.disabled) return;
      page = parseInt(btn.dataset.page, 10);
      load();
      window.scrollTo({ top: results.offsetTop - 20, behavior: "smooth" });
    });

    // Prefill filter dari query string (mis. datang dari /cari?bidang=Teknik).
    const url = new URLSearchParams(window.location.search);
    if (url.has("q")) q.value = url.get("q");
    if (url.has("sinta")) sinta.value = url.get("sinta");
    if (url.has("bidang")) {
      bidang.value = url.get("bidang");
      document.querySelectorAll(".js-chip").forEach((c) => {
        if (c.dataset.bidang === bidang.value) c.classList.add("is-active");
      });
    }
    if (url.has("fee")) fee.value = url.get("fee");

    load();
  }

  /* ---------- Sidebar mobile toggle ---------- */
  const toggle = document.getElementById("sidebarToggle");
  if (toggle) {
    toggle.addEventListener("click", () => document.body.classList.toggle("sidebar-open"));
  }

  /* ---------- Preview cover saat pilih file ---------- */
  const coverInput = document.getElementById("coverInput");
  const coverPreview = document.getElementById("coverPreview");
  if (coverInput && coverPreview) {
    coverInput.addEventListener("change", () => {
      const file = coverInput.files[0];
      if (!file) return;
      const url = URL.createObjectURL(file);
      coverPreview.innerHTML = `<img src="${url}" alt="Preview cover">`;
    });
  }

  /* ---------- Submit form jurnal (create/update via fetch) ---------- */
  const form = document.getElementById("journalForm");
  if (form) {
    const errBox = document.getElementById("formError");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      errBox.hidden = true;
      const submitBtn = form.querySelector('button[type="submit"]');
      submitBtn.disabled = true;
      submitBtn.textContent = "Menyimpan…";

      const fd = new FormData(form);
      // Jangan kirim file kosong (agar cover lama dipertahankan saat edit).
      const coverField = form.querySelector('input[type="file"]');
      if (coverField && (!coverField.files || coverField.files.length === 0)) {
        fd.delete("cover");
      }

      try {
        const res = await fetch(form.dataset.action, { method: form.dataset.method, body: fd });
        const data = await res.json().catch(() => ({}));
        if (res.ok) {
          window.location.href = data.redirect || "/admin/journals";
          return;
        }
        errBox.textContent = data.detail || "Gagal menyimpan jurnal.";
        errBox.hidden = false;
      } catch (err) {
        errBox.textContent = "Terjadi kesalahan jaringan.";
        errBox.hidden = false;
      }
      submitBtn.disabled = false;
      submitBtn.textContent = form.dataset.method === "PUT" ? "Simpan Perubahan" : "Simpan Jurnal";
    });
  }

  /* ---------- Hapus jurnal ---------- */
  document.addEventListener("click", async (e) => {
    const btn = e.target.closest(".js-delete");
    if (!btn) return;
    const nama = btn.dataset.nama || "jurnal ini";
    if (!confirm(`Hapus "${nama}"? Tindakan ini tidak bisa dibatalkan.`)) return;
    btn.disabled = true;
    try {
      const res = await fetch(`/api/journals/${btn.dataset.id}`, { method: "DELETE" });
      if (res.ok) {
        btn.closest("tr").remove();
      } else {
        alert("Gagal menghapus jurnal.");
        btn.disabled = false;
      }
    } catch (err) {
      alert("Terjadi kesalahan jaringan.");
      btn.disabled = false;
    }
  });

  /* ---------- Hapus user (admin) ---------- */
  document.addEventListener("click", async (e) => {
    const btn = e.target.closest(".js-delete-user");
    if (!btn) return;
    const nama = btn.dataset.nama || "user ini";
    if (!confirm(`Hapus user "${nama}"? Bookmark & riwayatnya ikut terhapus.`)) return;
    btn.disabled = true;
    try {
      const res = await fetch(`/api/users/${btn.dataset.id}`, { method: "DELETE" });
      if (res.ok) {
        btn.closest("tr").remove();
      } else {
        alert("Gagal menghapus user.");
        btn.disabled = false;
      }
    } catch (err) {
      alert("Terjadi kesalahan jaringan.");
      btn.disabled = false;
    }
  });

  /* ---------- Bookmark toggle (halaman detail) ---------- */
  const bmBtn = document.getElementById("bookmarkBtn");
  if (bmBtn) {
    bmBtn.addEventListener("click", async () => {
      bmBtn.disabled = true;
      try {
        const res = await fetch(`/api/bookmark/${bmBtn.dataset.id}`, { method: "POST" });
        if (res.ok) {
          const data = await res.json();
          const on = data.bookmarked;
          bmBtn.classList.toggle("is-bookmarked", on);
          bmBtn.setAttribute("aria-pressed", on ? "true" : "false");
          bmBtn.querySelector(".bm-star").textContent = on ? "★" : "☆";
          bmBtn.querySelector(".bm-label").textContent = on ? "Tersimpan" : "Bookmark";
        } else if (res.status === 401) {
          window.location.href = "/masuk";
        } else {
          alert("Gagal menyimpan bookmark.");
        }
      } catch (err) {
        alert("Terjadi kesalahan jaringan.");
      }
      bmBtn.disabled = false;
    });
  }

  /* ---------- Simpan pencarian (halaman cari) ---------- */
  const saveBtn = document.getElementById("saveSearchBtn");
  if (saveBtn) {
    saveBtn.addEventListener("click", async () => {
      saveBtn.disabled = true;
      const fd = new FormData();
      const g = (id) => document.getElementById(id);
      if (g("q") && g("q").value.trim()) fd.set("q", g("q").value.trim());
      if (g("sinta") && g("sinta").value) fd.set("sinta", g("sinta").value);
      if (g("bidang") && g("bidang").value) fd.set("bidang", g("bidang").value);
      if (g("fee") && g("fee").value) fd.set("fee", g("fee").value);
      try {
        const res = await fetch("/api/riwayat", { method: "POST", body: fd });
        if (res.ok) {
          const msg = document.getElementById("saveSearchMsg");
          if (msg) msg.hidden = false;
        } else if (res.status === 401) {
          window.location.href = "/masuk";
        } else {
          alert("Gagal menyimpan pencarian.");
        }
      } catch (err) {
        alert("Terjadi kesalahan jaringan.");
      }
      saveBtn.disabled = false;
    });
  }

  /* ---------- Hapus pencarian tersimpan ---------- */
  document.addEventListener("click", async (e) => {
    const btn = e.target.closest(".js-delete-search");
    if (!btn) return;
    btn.disabled = true;
    try {
      const res = await fetch(`/api/riwayat/${btn.dataset.id}`, { method: "DELETE" });
      if (res.ok) {
        btn.closest(".history-item").remove();
      } else {
        alert("Gagal menghapus.");
        btn.disabled = false;
      }
    } catch (err) {
      alert("Terjadi kesalahan jaringan.");
      btn.disabled = false;
    }
  });
})();
