from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from datetime import datetime, timedelta
import requests
import json
import calendar
import os

app = Flask(__name__, static_folder='.')
CORS(app)

# Códigos das séries do BCB
INDICES_BCB = {
    "IPCA": 433,
    "INPC": 188,
    "SELIC": 11,
    "CDI": 12,
    "IGP-M": 189,
    "TR": 226
}

# Cache simples em memória
cache = {}

def get_cache_key(indice, data_inicial, data_final):
    return f"{indice}_{data_inicial}_{data_final}"

def get_from_cache(key):
    return cache.get(key)

def save_to_cache(key, data):
    cache[key] = data

def buscar_dados_bcb(codigo_serie, data_inicial, data_final):
    """Busca dados da API do BCB"""
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo_serie}/dados"
    params = {
        'formato': 'json',
        'dataInicial': data_inicial,
        'dataFinal': data_final
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        raise ValueError(f"Erro ao buscar dados do BCB: {str(e)}")


def buscar_tr_correta(data_str, proximo_mes_str):
    """
    Busca TR com dataFim = primeiro dia do próximo mês
    """
    cache_key = get_cache_key("TR", data_str, proximo_mes_str)
    cached = get_from_cache(cache_key)
    if cached:
        return cached
    
    dados = buscar_dados_bcb(INDICES_BCB["TR"], data_str, data_str)
    
    # Procurar o registro com dataFim = proximo_mes_str
    for registro in dados:
        if registro['dataFim'] == proximo_mes_str:
            valor = float(registro['valor'].replace(',', '.'))
            save_to_cache(cache_key, valor)
            return valor
    
    # Se não encontrar, pegar o último (maior período)
    if dados:
        valor = float(dados[-1]['valor'].replace(',', '.'))
        save_to_cache(cache_key, valor)
        return valor
    
    return None


def calcular_tr_prorata(data_inicial_str, data_final_str):
    """
    Calcula TR usando critério pro-rata die do BCB
    """
    dt_inicial = datetime.strptime(data_inicial_str, "%d/%m/%Y")
    dt_final = datetime.strptime(data_final_str, "%d/%m/%Y")
    
    fator_total = 1.0
    data_corrente = dt_inicial
    
    while data_corrente <= dt_final:
        primeiro_dia = datetime(data_corrente.year, data_corrente.month, 1)
        data_busca = primeiro_dia.strftime("%d/%m/%Y")
        
        # Calcular primeiro dia do próximo mês
        if data_corrente.month == 12:
            proximo_mes = datetime(data_corrente.year + 1, 1, 1)
        else:
            proximo_mes = datetime(data_corrente.year, data_corrente.month + 1, 1)
        proximo_mes_str = proximo_mes.strftime("%d/%m/%Y")
        
        tr_mensal = buscar_tr_correta(data_busca, proximo_mes_str)
        
        if tr_mensal is None:
            data_corrente = proximo_mes
            continue
        
        ultimo_dia_mes = calendar.monthrange(data_corrente.year, data_corrente.month)[1]
        
        # Determinar período efetivo
        if data_corrente.month == dt_inicial.month and data_corrente.year == dt_inicial.year:
            # Primeiro mês: INCLUINDO dia inicial
            dia_inicio = dt_inicial.day
            dia_fim = ultimo_dia_mes
            dias_periodo = dia_fim - dia_inicio + 1
        elif data_corrente.month == dt_final.month and data_corrente.year == dt_final.year:
            # Último mês: EXCLUINDO dia 1º
            dia_inicio = 2
            dia_fim = dt_final.day
            dias_periodo = dia_fim - 1
        else:
            # Mês intermediário: mês completo
            dias_periodo = ultimo_dia_mes
        
        # Calcular TR pro-rata
        tr_prorata = tr_mensal * (dias_periodo / ultimo_dia_mes)
        fator_mes = 1 + (tr_prorata / 100)
        fator_total *= fator_mes
        
        data_corrente = proximo_mes
    
    return fator_total


def calcular_fator_mensal(dados_serie):
    """Calcula fator usando apenas dia 1º de cada mês"""
    fator = 1.0
    for item in dados_serie:
        data = datetime.strptime(item['data'], '%d/%m/%Y')
        if data.day == 1:
            valor = float(item['valor'].replace(',', '.'))
            fator *= (1 + valor / 100)
    return fator


def calcular_fator_diario(dados_serie):
    """Calcula fator usando todos os dias"""
    fator = 1.0
    for item in dados_serie:
        valor = float(item['valor'].replace(',', '.'))
        fator *= (1 + valor / 100)
    return fator


@app.route('/')
def index():
    """Serve o arquivo HTML principal"""
    return send_from_directory('.', 'index.html')


@app.route('/calcular', methods=['POST'])
def calcular():
    try:
        dados = request.json
        indice = dados.get('indice')
        data_inicial = dados.get('data_inicial')
        data_final = dados.get('data_final')
        valor = float(dados.get('valor', 0))
        
        # Validações básicas
        if not all([indice, data_inicial, data_final, valor]):
            return jsonify({"sucesso": False, "mensagem": "Parâmetros incompletos"}), 400
        
        if indice not in INDICES_BCB:
            return jsonify({"sucesso": False, "mensagem": f"Índice '{indice}' não disponível"}), 400
        
        # Validar formato de datas
        try:
            dt_inicial = datetime.strptime(data_inicial, "%d/%m/%Y")
            dt_final = datetime.strptime(data_final, "%d/%m/%Y")
        except ValueError:
            return jsonify({"sucesso": False, "mensagem": "Formato de data inválido. Use DD/MM/AAAA"}), 400
        
        # Validar ordem das datas
        if dt_inicial > dt_final:
            return jsonify({"sucesso": False, "mensagem": "Data inicial deve ser anterior à data final"}), 400
        
        # Calcular correção
        if indice == "TR":
            fator = calcular_tr_prorata(data_inicial, data_final)
        else:
            cache_key = get_cache_key(indice, data_inicial, data_final)
            dados_serie = get_from_cache(cache_key)
            
            if not dados_serie:
                dados_serie = buscar_dados_bcb(INDICES_BCB[indice], data_inicial, data_final)
                save_to_cache(cache_key, dados_serie)
            
            if not dados_serie:
                return jsonify({"sucesso": False, "mensagem": "Nenhum dado encontrado para o período"}), 404
            
            # SELIC e CDI usam valores diários
            if indice in ["SELIC", "CDI"]:
                fator = calcular_fator_diario(dados_serie)
            else:
                # IPCA, INPC, IGP-M usam valores mensais
                fator = calcular_fator_mensal(dados_serie)
        
        valor_corrigido = valor * fator
        percentual = (fator - 1) * 100
        
        return jsonify({
            "sucesso": True,
            "indice": indice,
            "data_inicial": data_inicial,
            "data_final": data_final,
            "valor_original": valor,
            "valor_corrigido": round(valor_corrigido, 2),
            "fator": fator,
            "percentual": round(percentual, 6)
        })
        
    except Exception as e:
        return jsonify({"sucesso": False, "mensagem": str(e)}), 500


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
