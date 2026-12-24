// Tradução dos textos gerados no navegador (o dicionário só vem quando a página está em inglês).
window.tr = (() => {
  const textos = JSON.parse(document.getElementById("textos")?.textContent || "{}");
  return (texto, dados = {}) =>
    Object.entries(dados).reduce((t, [k, v]) => t.replace(`{${k}}`, v), textos[texto] || texto);
})();

// Modo escuro: troca na hora e guarda em cookie, para o servidor já montar a página certa.
document.addEventListener("click", (e) => {
  const botao = e.target.closest("[data-tema-botao]");
  if (!botao) return;
  const tema = document.documentElement.dataset.tema === "escuro" ? "claro" : "escuro";
  document.documentElement.dataset.tema = tema;
  document.cookie = `tema=${tema}; path=/; max-age=31536000; SameSite=Lax`;
  botao.textContent = window.tr(tema === "escuro" ? "Modo claro" : "Modo escuro");
});

// Botão de voltar ao topo: aparece depois de rolar a página.
(() => {
  const botao = document.querySelector("[data-topo]");
  const conferir = () => { botao.hidden = window.scrollY < 200; };
  window.addEventListener("scroll", conferir, { passive: true });
  botao.addEventListener("click", () => {
    const suave = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: suave ? "smooth" : "auto" });
  });
  conferir();
})();

// Confirmação antes de ações destrutivas e botão de copiar link.
document.addEventListener("submit", (e) => {
  const texto = e.target.dataset.confirmar;
  if (texto && !window.confirm(texto)) e.preventDefault();
});

document.addEventListener("click", (e) => {
  if (!e.target.matches("[data-copiar]")) return;
  const campo = e.target.previousElementSibling;
  campo.select();
  navigator.clipboard?.writeText(campo.value);
  e.target.textContent = window.tr("Copiado!");
});

// Olhinho para ver a senha.
for (const campo of document.querySelectorAll("input[type=password]")) {
  const caixa = document.createElement("span");
  caixa.className = "senha";
  const olho = document.createElement("button");
  olho.type = "button";
  olho.className = "olho";
  olho.setAttribute("aria-label", window.tr("Mostrar senha"));
  olho.setAttribute("aria-pressed", "false");
  olho.textContent = "👁";
  olho.addEventListener("click", () => {
    const mostrar = campo.type === "password";
    campo.type = mostrar ? "text" : "password";
    olho.setAttribute("aria-pressed", String(mostrar));
    olho.setAttribute("aria-label", window.tr(mostrar ? "Ocultar senha" : "Mostrar senha"));
  });
  campo.replaceWith(caixa);
  caixa.append(campo, olho);
}

// Marca as regras da senha enquanto a pessoa digita (o servidor confere de novo).
for (const campo of document.querySelectorAll("[data-regras]")) {
  const lista = campo.closest("form").querySelector(".regras");
  const testes = {
    tamanho: (s) => s.length >= 8,
    letra: (s) => /\p{L}/u.test(s),
    numero: (s) => /\d/.test(s),
    especial: (s) => /[^\p{L}\p{N}\s]/u.test(s),
  };
  campo.addEventListener("input", () => {
    for (const [nome, teste] of Object.entries(testes)) {
      lista.querySelector(`[data-regra=${nome}]`).classList.toggle("ok", teste(campo.value));
    }
  });
}

// Padrão de escrita já na digitação: caixa alta; e-mail em minúsculas. O servidor repete a regra.
(() => {
  const padronizar = (campo) => {
    if (!campo.matches("input, textarea") || campo.readOnly || campo.closest("[data-livre], .senha")) return;
    if (campo.type === "email") {
      const novo = campo.value.toLowerCase();
      if (novo !== campo.value) campo.value = novo;
    } else if (campo.type === "text" || campo.tagName === "TEXTAREA") {
      const novo = campo.value.toUpperCase();
      if (novo === campo.value) return;
      const [inicio, fim] = [campo.selectionStart, campo.selectionEnd];
      campo.value = novo;
      campo.setSelectionRange(inicio, fim); // o cursor fica onde estava
    }
  };
  // Na fase de captura, para os outros scripts já lerem o valor padronizado.
  document.addEventListener("input", (e) => { if (!e.isComposing) padronizar(e.target); }, true);
  document.addEventListener("compositionend", (e) => padronizar(e.target), true);
})();

// No celular as tabelas viram cartões: cada célula leva o título da sua coluna.
for (const tabela of document.querySelectorAll("table")) {
  const titulos = [...tabela.querySelectorAll("th")].map((th) => th.textContent.trim());
  for (const linha of tabela.rows) {
    [...linha.cells].forEach((celula, i) => { if (titulos[i]) celula.dataset.rotulo = titulos[i]; });
  }
}
