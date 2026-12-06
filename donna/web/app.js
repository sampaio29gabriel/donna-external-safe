"use strict";

const painel = document.querySelector("#painel");
const estado = document.querySelector("#estado");
const titulo = document.querySelector("#titulo");

function no(tag, texto = "", classe = "") {
  const elemento = document.createElement(tag);
  if (texto) elemento.textContent = texto;
  if (classe) elemento.className = classe;
  return elemento;
}

function aviso(texto, erro = false) {
  estado.textContent = texto;
  estado.classList.toggle("erro", erro);
}

async function api(caminho, dados) {
  let resposta;
  let resultado;
  try {
    resposta = await fetch("/api/v2" + caminho, dados === undefined ? {} : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(dados),
    });
    resultado = await resposta.json();
  } catch {
    throw new Error("A API local não respondeu. Confira se a Donna está aberta e tente novamente.");
  }
  if (!resposta.ok) throw new Error(resultado.erro || "A ação não pôde ser concluída.");
  return resultado;
}

function cartao(tituloCartao) {
  const elemento = no("div", "", "cartao");
  if (tituloCartao) elemento.append(no("h2", tituloCartao));
  return elemento;
}

function botao(texto, acao, classe = "") {
  const elemento = no("button", texto, classe);
  elemento.type = "button";
  elemento.addEventListener("click", acao);
  return elemento;
}

async function hoje() {
  const resultado = await api("/today");
  const bloco = cartao();
  bloco.append(no("p", resultado.texto || "Nenhum fato novo hoje.", "texto"));
  painel.append(bloco);
}

async function projetos() {
  const { projects } = await api("/projects");
  if (!projects.length) painel.append(no("p", "Nenhum projeto disponível."));
  for (const projeto of projects) {
    const bloco = cartao(projeto.nome);
    const criar = botao("Iniciar demonstração", async () => {
      criar.disabled = true;
      aviso("Criando execução…");
      try {
        await api("/demo/runs", {});
        aviso("Execução criada. A aprovação está em Ações.");
      } catch (erro) {
        aviso(erro.message, true);
      } finally {
        criar.disabled = false;
      }
    });
    bloco.append(criar);
    painel.append(bloco);
  }
}

const estadosDeAcao = {
  pending: "Pendente",
  approved: "Aprovada",
  rejected: "Rejeitada",
  cancelled: "Cancelada",
};

async function acoes() {
  const { actions } = await api("/actions");
  painel.append(no("p", "As decisões desta tela valem só para a demonstração local."));
  if (!actions.length) {
    painel.append(no("p", "Nenhuma ação nesta sessão."));
    return;
  }
  const lista = no("ul", "", "lista");
  for (const acao of actions) {
    const linha = no("li", "", "cartao");
    const nome = no("h2", acao.titulo);
    const situacao = no("span", estadosDeAcao[acao.status] || acao.status, "estado-da-acao");
    linha.append(nome, situacao);
    if (acao.status === "pending") {
      const opcoes = no("div", "", "acoes");
      for (const [verbo, rotulo] of [["approve", "Aprovar"], ["reject", "Rejeitar"]]) {
        const controle = botao(rotulo, async () => {
          for (const botao of opcoes.children) botao.disabled = true;
          aviso("Registrando decisão…");
          try {
            const resultado = await api("/actions/" + encodeURIComponent(acao.id) + "/" + verbo, {});
            situacao.textContent = estadosDeAcao[resultado.action.status];
            nome.tabIndex = -1;
            nome.focus();
            opcoes.remove();
            aviso(resultado.alterada ? "Decisão registrada." : "A decisão já havia sido registrada.");
          } catch (erro) {
            aviso(erro.message, true);
            for (const botao of opcoes.children) botao.disabled = false;
            controle.focus();
          }
        }, verbo === "reject" ? "secundario" : "");
        controle.setAttribute("aria-label", rotulo + ": " + acao.titulo);
        opcoes.append(controle);
      }
      linha.append(opcoes);
    }
    lista.append(linha);
  }
  painel.append(lista);
}

function conversar() {
  const formulario = no("form", "", "cartao");
  const label = no("label", "Pergunta");
  const entrada = no("textarea");
  entrada.id = "pergunta";
  entrada.name = "pergunta";
  entrada.maxLength = 2000;
  entrada.required = true;
  label.htmlFor = entrada.id;
  const enviar = no("button", "Perguntar");
  const bloco = cartao("Resposta");
  bloco.hidden = true;
  const resposta = no("p", "", "texto");
  bloco.append(resposta);
  formulario.append(label, entrada, enviar);
  formulario.addEventListener("submit", async evento => {
    evento.preventDefault();
    if (enviar.disabled) return;
    if (!entrada.value.trim()) {
      aviso("Digite uma pergunta.", true);
      entrada.focus();
      return;
    }
    enviar.disabled = true;
    aviso("Consultando a Donna…");
    try {
      const resultado = await api("/command", { pergunta: entrada.value });
      resposta.textContent = resultado.texto || "Nenhum fato novo.";
      bloco.hidden = false;
      aviso("Resposta disponível.");
    } catch (erro) {
      aviso(erro.message, true);
    } finally {
      enviar.disabled = false;
    }
  });
  painel.append(formulario, bloco);
}

async function sistema() {
  const [status, { integrations }, { runtimes }] = await Promise.all([
    api("/system/status"), api("/system/integrations"), api("/system/runtimes"),
  ]);
  const bloco = cartao("Capacidades");
  const lista = no("dl");
  const entradas = [
    ["Modo", status.modo === "demonstracao" ? "Demonstração" : status.modo],
    ...[...integrations, ...runtimes].map(item => [item.id, item.rotulo]),
  ];
  for (const [nome, valor] of entradas) {
    const linha = no("div");
    linha.append(no("dt", nome), no("dd", valor));
    lista.append(linha);
  }
  bloco.append(lista);
  painel.append(bloco);
}

const paginas = {
  "/hoje": ["Hoje", hoje],
  "/projetos": ["Projetos", projetos],
  "/acoes": ["Ações", acoes],
  "/conversar": ["Conversar", conversar],
  "/sistema": ["Sistema", sistema],
};
const caminho = location.pathname === "/" ? "/hoje" : location.pathname;
const [nome, renderizar] = paginas[caminho] || paginas["/hoje"];
titulo.textContent = nome;
document.title = nome + " · Donna";
document.querySelector("nav a[href='" + caminho + "']")?.setAttribute("aria-current", "page");

async function carregar() {
  painel.replaceChildren();
  painel.setAttribute("aria-busy", "true");
  aviso("Carregando…");
  try {
    await renderizar();
    aviso("");
  } catch (erro) {
    aviso(erro.message || "Falha ao consultar a API local.", true);
    painel.append(botao("Tentar novamente", carregar));
  } finally {
    painel.setAttribute("aria-busy", "false");
  }
}

carregar();
