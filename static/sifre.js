document.querySelectorAll('input[type="password"]').forEach((kutu) => {
  const sarici = document.createElement("div");
  sarici.className = "sifre-kutusu";
  kutu.before(sarici);

  const dugme = document.createElement("button");
  dugme.type = "button";
  dugme.className = "goster";
  dugme.textContent = "Göster";
  dugme.setAttribute("aria-label", "Şifreyi göster");
  sarici.append(kutu, dugme);

  const ayarla = (acik) => {
    kutu.type = acik ? "text" : "password";
    dugme.textContent = acik ? "Gizle" : "Göster";
    dugme.setAttribute("aria-label", acik ? "Şifreyi gizle" : "Şifreyi göster");
  };
  dugme.addEventListener("click", () => ayarla(kutu.type === "password"));
  kutu.form?.addEventListener("submit", () => ayarla(false));
});
