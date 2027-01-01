const form = document.querySelector(".ara");
const kutu = form.querySelector("input");
const panel = document.createElement("div");
panel.className = "oneriler";
panel.hidden = true;
form.append(panel);

let zamanlayici;
let istek;
let secili = -1;

function kapat() {
  clearTimeout(zamanlayici);
  istek?.abort();
  panel.hidden = true;
  secili = -1;
}

function satir(y) {
  const link = document.createElement("a");
  link.className = "oneri";
  link.href = `/yapim/${y.tur}-${y.id}`;

  const resim = document.createElement(y.afis ? "img" : "div");
  if (y.afis) {
    resim.src = `https://image.tmdb.org/t/p/w92${y.afis}`;
    resim.alt = "";
  } else {
    resim.className = "bos";
  }

  const yazi = document.createElement("div");
  const ad = document.createElement("b");
  const alt = document.createElement("small");
  ad.textContent = y.ad;
  alt.textContent = [y.tur === "dizi" ? "Dizi" : "Film", y.yil].filter(Boolean).join(" · ");
  yazi.append(ad, alt);
  link.append(resim, yazi);
  return link;
}

async function onerileriGetir(aranan) {
  istek = new AbortController();
  try {
    const cevap = await fetch(`/oneri?q=${encodeURIComponent(aranan)}`, { signal: istek.signal });
    if (!cevap.ok) return kapat();
    const sonuclar = await cevap.json();
    panel.replaceChildren(...sonuclar.map(satir));
    if (!sonuclar.length) {
      const yok = document.createElement("div");
      yok.className = "oneri-yok";
      yok.textContent = "Sonuç bulunamadı";
      panel.append(yok);
    }
    secili = -1;
    panel.hidden = false;
  } catch (hata) {
    if (hata.name !== "AbortError") kapat();
  }
}

kutu.addEventListener("input", () => {
  clearTimeout(zamanlayici);
  istek?.abort();
  const aranan = kutu.value.trim();
  if (aranan.length < 2) return kapat();
  zamanlayici = setTimeout(() => onerileriGetir(aranan), 250);
});

kutu.addEventListener("keydown", (olay) => {
  if (olay.key === "Escape") return kapat();
  const satirlar = [...panel.querySelectorAll(".oneri")];
  if (panel.hidden || !satirlar.length) return;
  if (olay.key === "ArrowDown" || olay.key === "ArrowUp") {
    olay.preventDefault();
    const yon = olay.key === "ArrowDown" ? 1 : -1;
    secili = secili < 0 && yon < 0 ? satirlar.length - 1 : (secili + yon + satirlar.length) % satirlar.length;
    satirlar.forEach((s, i) => s.classList.toggle("secili", i === secili));
  } else if (olay.key === "Enter" && secili >= 0) {
    olay.preventDefault();
    location.href = satirlar[secili].href;
  }
});

form.addEventListener("submit", kapat);
document.addEventListener("click", (olay) => {
  if (!form.contains(olay.target)) kapat();
});
