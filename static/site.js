// Sayfa kayınca üst menü koyulaşır.
const menuyuAyarla = () => document.body.classList.toggle("kaydi", scrollY > 40);
addEventListener("scroll", menuyuAyarla, { passive: true });
menuyuAyarla();

// Takip düğmesi sayfayı yenilemeden çalışır. Aynı yapımın bütün düğmeleri birlikte değişir.
function takibiGoster(yapim, takipte) {
  document.querySelectorAll(`.takip[data-yapim="${yapim}"]`).forEach((form) => {
    const dugme = form.querySelector("button");
    form.classList.toggle("takipte", takipte);
    form.action = takipte ? `/birak/${yapim}` : `/takip/${yapim.replace("-", "/")}`;
    dugme.setAttribute("aria-label", `${dugme.dataset.ad}: ${takipte ? "takipten çık" : "takip et"}`);
  });
}
document.querySelectorAll(".takip").forEach((form) => form.addEventListener("submit", async (olay) => {
  olay.preventDefault();
  if (form.dataset.bekliyor) return;
  const { yapim } = form.dataset;
  const onceki = form.classList.contains("takipte");
  const adres = form.action;
  form.dataset.bekliyor = "1";
  takibiGoster(yapim, !onceki);
  try {
    const cevap = await fetch(adres, { method: "POST", headers: { "X-Istek": "hizli" } });
    const sonuc = await cevap.json();
    if (sonuc.giris) {
      takibiGoster(yapim, onceki);
      location.href = sonuc.giris;
      return;
    }
    takibiGoster(yapim, sonuc.takipte);
    const listem = document.querySelector('.uyelik a[href="/listem"]');
    if (listem) {
      listem.querySelector(".sayi")?.remove();
      if (sonuc.sayi) {
        const sayi = document.createElement("span");
        sayi.className = "sayi";
        sayi.textContent = sonuc.sayi;
        listem.append(" ", sayi);
      }
    }
  } catch {
    takibiGoster(yapim, onceki);  // Bağlantı koptuysa eski hâline döner.
  } finally {
    delete form.dataset.bekliyor;
  }
}));

// Sıralar ekrana girdikçe yumuşakça belirir.
if ("IntersectionObserver" in window) {
  document.documentElement.classList.add("js");
  const gozcu = new IntersectionObserver((girenler) => girenler.forEach((g) => {
    if (!g.isIntersecting) return;
    g.target.classList.add("gorundu");
    gozcu.unobserve(g.target);
  }), { rootMargin: "0px 0px -40px" });
  document.querySelectorAll(".bolum-sira").forEach((b) => gozcu.observe(b));
}

// "Takip et" ve "Listeden çıkar" sonrası aynı yerde kal.
const yer = JSON.parse(sessionStorage.getItem("yer") || "null");
sessionStorage.removeItem("yer");
if (yer && yer.adres === location.pathname + location.search) scrollTo(0, yer.y);
document.addEventListener("submit", (olay) => {
  if (!olay.defaultPrevented && /^\/(takip|birak)\//.test(new URL(olay.target.action).pathname)) {
    sessionStorage.setItem("yer", JSON.stringify({ adres: location.pathname + location.search, y: scrollY }));
  }
});

// Yatay sıralara ok düğmeleri.
document.querySelectorAll(".sira").forEach((sira) => {
  const kutu = document.createElement("div");
  kutu.className = "sira-kutu";
  sira.before(kutu);
  kutu.append(sira);
  const oklar = [["geri", "‹", "Geri kaydır", -1], ["ileri", "›", "İleri kaydır", 1]].map(([sinif, isaret, ad, yon]) => {
    const ok = document.createElement("button");
    ok.type = "button";
    ok.className = `ok ${sinif}`;
    ok.textContent = isaret;
    ok.setAttribute("aria-label", ad);
    ok.addEventListener("click", () => sira.scrollBy({ left: yon * sira.clientWidth * 0.8, behavior: "smooth" }));
    kutu.append(ok);
    return ok;
  });
  const guncelle = () => {
    oklar[0].hidden = sira.scrollLeft < 8;
    oklar[1].hidden = sira.scrollLeft + sira.clientWidth > sira.scrollWidth - 8;
  };
  sira.addEventListener("scroll", guncelle, { passive: true });
  addEventListener("resize", guncelle);
  guncelle();
});

// Vitrin: kendiliğinden döner, üstüne gelince durur, noktalarla seçilir.
const vitrin = document.querySelector(".vitrin");
const slaytlar = vitrin ? [...vitrin.querySelectorAll(".slayt")] : [];
if (slaytlar.length > 1) {
  let aktif = 0;
  let durdu = false;
  const noktalar = document.createElement("div");
  noktalar.className = "noktalar";
  const goster = (i) => {
    aktif = i;
    slaytlar.forEach((s, n) => s.classList.toggle("aktif", n === i));
    [...noktalar.children].forEach((d, n) => d.setAttribute("aria-current", n === i));
  };
  slaytlar.forEach((_, i) => {
    const nokta = document.createElement("button");
    nokta.type = "button";
    nokta.setAttribute("aria-label", `${i + 1}. film`);
    nokta.addEventListener("click", () => goster(i));
    noktalar.append(nokta);
  });
  [["geri", "‹", "Önceki film", -1], ["ileri", "›", "Sonraki film", 1]].forEach(([sinif, isaret, ad, yon]) => {
    const ok = document.createElement("button");
    ok.type = "button";
    ok.className = `vitrin-ok ${sinif}`;
    ok.textContent = isaret;
    ok.setAttribute("aria-label", ad);
    ok.addEventListener("click", () => goster((aktif + yon + slaytlar.length) % slaytlar.length));
    vitrin.append(ok);
  });
  vitrin.append(noktalar);
  goster(0);
  vitrin.addEventListener("mouseenter", () => { durdu = true; });
  vitrin.addEventListener("mouseleave", () => { durdu = false; });
  setInterval(() => { if (!durdu) goster((aktif + 1) % slaytlar.length); }, 7000);
}

// Kategoriler menüsü dışarı tıklayınca ya da Esc ile kapanır.
const acilir = document.querySelector(".acilir");
if (acilir) {
  document.addEventListener("click", (olay) => { if (!acilir.contains(olay.target)) acilir.open = false; });
  document.addEventListener("keydown", (olay) => {
    if (olay.key === "Escape" && acilir.open) {
      acilir.open = false;
      acilir.querySelector("summary").focus();
    }
  });
}

// Tür ya da sıralama seçilince liste hemen yenilenir.
document.querySelectorAll(".suzgec select").forEach((s) => s.addEventListener("change", () => s.form.submit()));
