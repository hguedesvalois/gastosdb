/* ==========================================================================
   app.js — o "cérebro" do dashboard
   ==========================================================================
   O que este arquivo faz, em ordem:

     1) espera a página carregar;
     2) busca o arquivo output/financeiro.csv;
     3) transforma o texto do CSV numa lista de gastos;
     4) soma os gastos por mês e por categoria;
     5) desenha as barras e preenche os cartões.

   Não usamos nenhuma biblioteca externa. Tudo aqui é JavaScript puro,
   o que torna o código maior, mas também mais fácil de entender.
   ========================================================================== */

// CAMINHO_DO_CSV é relativo a esta pasta (dashboard/).
// ".." quer dizer "suba uma pasta"; de lá entramos em output/.
const CAMINHO_DO_CSV = "../output/financeiro.csv";

// Nomes dos meses em português. new Date() conta meses de 0 a 11,
// então guardamos essa lista para mostrar "jan" em vez de "0".
const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

// DOMContentLoaded é o evento que avisa: "o HTML já está pronto".
// Só então procuramos os elementos da página e começamos.
document.addEventListener("DOMContentLoaded", iniciar);


// --------------------------------------------------------------------------
// 1) FUNÇÃO PRINCIPAL
// --------------------------------------------------------------------------

function iniciar() {
  definirMensagem("A ler os dados...");

  // carregarGastos() é "assíncrona": ela demora um pouco porque precisa
  // buscar o arquivo. .then() roda quando ela terminar com sucesso.
  // .catch() roda se der algum erro (arquivo não encontrado, por exemplo).
  carregarGastos()
    .then((gastos) => {
      if (gastos.length === 0) {
        mostrarErro("O arquivo foi lido, mas não encontrei gastos nele.");
        return;
      }

      atualizarResumo(gastos);
      desenharGrafico("grafico-meses", resumirPorMes(gastos), "mes");
      desenharGrafico("grafico-categorias", resumirPorCategoria(gastos), "categoria");

      // Tudo pronto: escondemos a mensagem de "carregando".
      definirMensagem("");
    })
    .catch((erro) => {
      // console.error aparece no console do navegador (F12). Ajuda a depurar.
      console.error(erro);
      mostrarErro(
        "Não consegui ler output/financeiro.csv. " +
        "Abra um terminal na pasta gastosDB, rode " +
        "python3 -m http.server 8000 e visite " +
        "http://localhost:8000/dashboard/"
      );
    });
}


// --------------------------------------------------------------------------
// 2) LER E ENTENDER O CSV
// --------------------------------------------------------------------------

async function carregarGastos() {
  // fetch() busca o arquivo. É o equivalente a "abrir o arquivo" no navegador.
  const resposta = await fetch(CAMINHO_DO_CSV);

  // resposta.ok é false se o arquivo não existir (erro 404, por exemplo).
  if (!resposta.ok) {
    throw new Error("Arquivo não encontrado: " + CAMINHO_DO_CSV);
  }

  // text() devolve o conteúdo bruto do arquivo como uma única string.
  const texto = await resposta.text();
  const linhas = parseCsv(texto);

  // A primeira linha do CSV é o cabeçalho (nomes das colunas).
  if (linhas.length < 2) {
    return [];
  }

  // Transformamos cada nome de coluna num "apelido" simples.
  // "Valor(€)" vira "valor", "Descrição" vira "descricao".
  const cabecalho = linhas[0].map(normalizarTexto);

  // indice é um dicionário: nome da coluna -> posição dela na linha.
  // Exemplo: { gastos: 0, valor: 1, descricao: 2, data: 3 }
  const indice = {};
  cabecalho.forEach((nome, posicao) => {
    indice[nome] = posicao;
  });

  // Se alguma coluna obrigatória faltar, avisamos em vez de gerar lixo.
  for (const nome of ["gastos", "valor", "descricao", "data"]) {
    if (indice[nome] === undefined) {
      throw new Error("Coluna faltando no CSV: " + nome);
    }
  }

  const gastos = [];

  // slice(1) pula o cabeçalho e percorre só as linhas de dados.
  for (const linha of linhas.slice(1)) {
    const nome = (linha[indice.gastos] || "").trim();
    if (nome === "") {
      continue; // linha vazia: ignora
    }

    const valor = parseValor(linha[indice.valor]);
    const categoria = (linha[indice.descricao] || "").trim().toLowerCase();
    const data = parseData(linha[indice.data]);

    // Number.isFinite(valor) confirma que deu para converter em número.
    // data.getTime() é NaN (não é número) se a data estiver errada.
    if (!Number.isFinite(valor) || Number.isNaN(data.getTime())) {
      continue;
    }

    // Cada gasto vira um objeto com 4 informações.
    gastos.push({ nome, valor, categoria, data });
  }

  return gastos;
}


/* --------------------------------------------------------------------------
   parseCsv — transforma o texto do arquivo numa lista de listas

   Por que não usar split(",")?
     Porque o valor "30,61" vem entre aspas:  MercadoDia,"30,61",comida,...
     Um split simples quebraria esse número ao meio.
     Este código respeita as aspas: uma vírgula dentro de aspas é parte do texto.

   Resultado esperado para uma linha:
     ["MercadoDia", "30,61", "comida", "03-09-26"]
   -------------------------------------------------------------------------- */
function parseCsv(texto) {
  // \uFEFF é uma marquinha invisível (BOM) que o Excel coloca no começo.
  // Sem tirar ela, o primeiro cabeçalho viraria "\uFEFFGastos".
  const conteudo = texto.replace(/^\uFEFF/, "");

  const linhas = [];
  let linhaAtual = [];
  let celula = "";
  let dentroDeAspas = false;

  // Percorremos o texto letra por letra.
  for (let i = 0; i < conteudo.length; i++) {
    const caractere = conteudo[i];

    if (dentroDeAspas) {
      // Dentro das aspas, vírgula e quebra de linha são texto normal.
      if (caractere === '"') {
        // Duas aspas seguidas ("") quer dizer uma aspas de verdade dentro do texto.
        if (conteudo[i + 1] === '"') {
          celula += '"';
          i++; // pulamos a segunda aspas
        } else {
          dentroDeAspas = false; // fecha a aspas
        }
      } else {
        celula += caractere;
      }
      continue;
    }

    // Fora das aspas, cada símbolo tem um significado.
    if (caractere === '"') {
      dentroDeAspas = true;
    } else if (caractere === ",") {
      // Vírgula termina a célula atual e começa outra.
      linhaAtual.push(celula);
      celula = "";
    } else if (caractere === "\n") {
      // Quebra de linha termina a linha atual.
      linhaAtual.push(celula);
      linhas.push(linhaAtual);
      linhaAtual = [];
      celula = "";
    } else if (caractere !== "\r") {
      // \r faz parte da quebra de linha do Windows; ignoramos.
      // Qualquer outro caractere é acrescentado à célula.
      celula += caractere;
    }
  }

  // Se o arquivo não termina com quebra de linha, guardamos a última linha.
  if (celula !== "" || linhaAtual.length > 0) {
    linhaAtual.push(celula);
    linhas.push(linhaAtual);
  }

  // Remove linhas totalmente vazias (podem sobrar do final do arquivo).
  return linhas.filter((linha) => linha.some((celula) => celula.trim() !== ""));
}


/* --------------------------------------------------------------------------
   normalizarTexto — remove acentos e símbolos para comparar cabeçalhos

   "Descrição" -> "descricao"
   "Valor(€)"  -> "valor"
   -------------------------------------------------------------------------- */
function normalizarTexto(texto) {
  return String(texto)
    .normalize("NFD")                 // separa o acento da letra
    .replace(/[\u0300-\u036f]/g, "")  // apaga o acento
    .toLowerCase()                    // deixa minúsculo
    .replace(/[^a-z0-9]+/g, "-")      // troca tudo que não é letra/número por "-"
    .replace(/^-|-$/g, "");           // tira "-" das pontas
}


/* --------------------------------------------------------------------------
   parseValor — "30,61" -> 30.61

   O JavaScript entende número com ponto decimal. O CSV usa vírgula.
   Então nós trocamos a vírgula por ponto antes de converter.
   -------------------------------------------------------------------------- */
function parseValor(texto) {
  const limpo = String(texto).replace(/\s/g, "").replace(",", ".");
  return Number(limpo);
}


/* --------------------------------------------------------------------------
   parseData — "03-09-26" -> 9 de março de 2026

   O formato do CSV é MM-DD-YY (mês-ano-dia), igual ao histórico.
   new Date(ano, mes, dia) conta meses de 0 a 11, por isso subtraímos 1 do mês.
   -------------------------------------------------------------------------- */
function parseData(texto) {
  const partes = String(texto).trim().split("-");
  if (partes.length !== 3) {
    return new Date(NaN); // data inválida
  }

  const mes = Number(partes[0]);
  const dia = Number(partes[1]);
  const ano = 2000 + Number(partes[2]);

  if (mes < 1 || mes > 12 || dia < 1 || dia > 31) {
    return new Date(NaN);
  }

  return new Date(ano, mes - 1, dia);
}


// --------------------------------------------------------------------------
// 3) SOMAS E AGRUPAMENTOS
// --------------------------------------------------------------------------
// Map é como um dicionário: guardamos valores usando uma chave.
// Exemplo: chave "2026-11" -> valor { rotulo: "nov/26",valor: 123 }.

function resumirPorMes(gastos) {
  const grupos = new Map();

  for (const gasto of gastos) {
    const data = gasto.data;
    const mesComZero = String(data.getMonth() + 1).padStart(2, "0");
    const chave = data.getFullYear() + "-" + mesComZero;
    const rotulo = MESES[data.getMonth()] + "/" + String(data.getFullYear()).slice(2);

    // Se a chave ainda não existe, criamos um grupo novo com valor zero.
    if (!grupos.has(chave)) {
      grupos.set(chave, { rotulo, valor: 0, ordem: chave });
    }

    // Soma o gasto atual ao grupo dele.
    grupos.get(chave).valor += gasto.valor;
  }

  // Transformamos o Map em lista e ordenamos pela chave (2026-01, 2026-02...).
  return Array.from(grupos.values()).sort((a, b) => a.ordem.localeCompare(b.ordem));
}


function resumirPorCategoria(gastos) {
  const grupos = new Map();

  for (const gasto of gastos) {
    const rotulo = gasto.categoria === "" ? "outros" : gasto.categoria;

    if (!grupos.has(rotulo)) {
      grupos.set(rotulo, { rotulo, valor: 0 });
    }

    grupos.get(rotulo).valor += gasto.valor;
  }

  // Aqui queremos o maior primeiro: b.valor - a.valor.
  return Array.from(grupos.values()).sort((a, b) => b.valor - a.valor);
}


// --------------------------------------------------------------------------
// 4) DESENHAR NA TELA
// --------------------------------------------------------------------------

function atualizarResumo(gastos) {
  const total = gastos.reduce((soma, gasto) => soma + gasto.valor, 0);
  const meses = resumirPorMes(gastos);
  const categorias = resumirPorCategoria(gastos);
  const media = meses.length > 0 ? total / meses.length : 0;

  definirTexto("card-total", formatarEuro(total));
  definirTexto("card-periodo", meses[0].rotulo + " — " + meses[meses.length - 1].rotulo);
  definirTexto("card-media", formatarEuro(media));
  definirTexto("card-categoria", categorias.length > 0 ? categorias[0].rotulo : "—");
}


/* --------------------------------------------------------------------------
   desenharGrafico — cria as barras dentro de uma <div>

   Cada barra é montada com 3 elementos:
     [ rótulo ] [ trilha com preenchimento ] [ valor ]

   A largura do preenchimento é uma porcentagem do maior valor:
     se o maior é 100 e este é 25, a barra fica com 25% da trilha.
   -------------------------------------------------------------------------- */
function desenharGrafico(idDoElemento, dados, tipo) {
  const area = document.getElementById(idDoElemento);

  // Apaga o conteúdo anterior (importante se o gráfico for redesenhado).
  area.textContent = "";

  if (dados.length === 0) {
    area.textContent = "Sem dados para mostrar.";
    return;
  }

  // Math.max(...lista) pega o maior valor da lista.
  const maiorValor = Math.max.apply(null, dados.map((item) => item.valor));

  for (const item of dados) {
    // Criamos os elementos com document.createElement e depois os enxertamos.
    const linha = document.createElement("div");
    linha.className = "barra-linha";

    const rotulo = document.createElement("span");
    rotulo.className = "barra-rotulo";
    rotulo.textContent = item.rotulo;

    const faixa = document.createElement("div");
    faixa.className = "barra-faixa";

    const preenchimento = document.createElement("div");
    preenchimento.className = "barra-preenchimento";

    // data-* são atributos extras que o CSS usa para escolher a cor.
    preenchimento.dataset.tipo = tipo;
    preenchimento.dataset.categoria = normalizarTexto(item.rotulo);

    const porcentagem = maiorValor > 0 ? (item.valor / maiorValor) * 100 : 0;
    preenchimento.style.width = porcentagem.toFixed(2) + "%";

    // title mostra um balãozinho quando o mouse passa por cima.
    const descricao = item.rotulo + ": " + formatarEuro(item.valor);
    preenchimento.title = descricao;
    preenchimento.setAttribute("aria-label", descricao);

    faixa.appendChild(preenchimento);

    const valor = document.createElement("span");
    valor.className = "barra-valor";
    valor.textContent = formatarCurto(item.valor);

    // append() coloca os três elementos dentro da linha, na ordem certa.
    linha.append(rotulo, faixa, valor);
    area.appendChild(linha);
  }
}


// --------------------------------------------------------------------------
// 5) AUXILIARES PEQUENOS
// --------------------------------------------------------------------------

function definirTexto(id, texto) {
  document.getElementById(id).textContent = texto;
}

function definirMensagem(texto) {
  const elemento = document.getElementById("estado");
  elemento.textContent = texto;
  // hidden = true esconde; hidden = false mostra.
  elemento.hidden = texto === "";
}

function mostrarErro(mensagem) {
  definirMensagem("");
  const caixa = document.getElementById("erro");
  caixa.textContent = mensagem;
  caixa.hidden = false;
}

function formatarEuro(valor) {
  // Intl.NumberFormat é um formatador de números do próprio navegador.
  // style: "currency" e currency: "EUR" geram algo como "1 234,56 €".
  return new Intl.NumberFormat("pt-PT", {
    style: "currency",
    currency: "EUR"
  }).format(valor);
}

function formatarCurto(valor) {
  // Mesmo formato, mas sem centavos, para caber no lado da barra.
  return new Intl.NumberFormat("pt-PT", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0
  }).format(valor);
}
