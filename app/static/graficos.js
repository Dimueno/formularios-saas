// Gráficos de barras e pizza em SVG, sem biblioteca externa.
(() => {
  const CORES = ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#a855f7", "#ec4899", "#64748b"];
  const NS = "http://www.w3.org/2000/svg";

  function svg(tag, atributos) {
    const no = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(atributos)) no.setAttribute(k, v);
    return no;
  }

  function texto(classe, conteudo) {
    const no = document.createElement("span");
    no.className = classe;
    no.textContent = conteudo;
    return no;
  }

  function barras(dados) {
    const caixa = document.createElement("div");
    caixa.className = "barras";
    const maior = Math.max(1, ...dados.map((d) => d.total));
    dados.forEach((d, i) => {
      const linha = document.createElement("div");
      linha.className = "barra";
      const desenho = svg("svg", { viewBox: "0 0 100 16", preserveAspectRatio: "none" });
      desenho.append(svg("rect", { width: (100 * d.total) / maior, height: 16, fill: CORES[i % CORES.length] }));
      linha.append(texto("texto", d.rotulo), desenho, texto("nota", d.total));
      caixa.append(linha);
    });
    return caixa;
  }

  function pizza(dados) {
    const soma = dados.reduce((s, d) => s + d.total, 0);
    if (!soma) return null;
    const desenho = svg("svg", { viewBox: "-1 -1 2 2", class: "pizza", role: "img", "aria-label": window.tr("Gráfico de pizza") });
    let inicio = -Math.PI / 2;
    dados.forEach((d, i) => {
      if (!d.total) return;
      const angulo = (2 * Math.PI * d.total) / soma;
      const cor = CORES[i % CORES.length];
      let fatia;
      if (d.total === soma) {
        fatia = svg("circle", { r: 1, fill: cor });
      } else {
        const p = (a) => `${Math.cos(a)} ${Math.sin(a)}`;
        fatia = svg("path", {
          d: `M0 0 L${p(inicio)} A1 1 0 ${angulo > Math.PI ? 1 : 0} 1 ${p(inicio + angulo)} Z`,
          fill: cor,
        });
      }
      const dica = svg("title", {});
      dica.textContent = `${d.rotulo}: ${d.percentual}%`;
      fatia.append(dica);
      desenho.append(fatia);
      inicio += angulo;
    });
    return desenho;
  }

  for (const caixa of document.querySelectorAll("[data-grafico]")) {
    const dados = JSON.parse(caixa.dataset.grafico);
    caixa.append(barras(dados));
    // Em caixas de seleção a soma passa de 100%, então pizza não faz sentido.
    const fatias = caixa.dataset.pizza === "1" ? pizza(dados) : null;
    if (fatias) caixa.append(fatias);
  }
})();
