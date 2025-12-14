# Calculadora do Cidadão - Deploy

Aplicação web para correção monetária e comparação de valores usando índices oficiais do Banco Central do Brasil.

## Funcionalidades

- Correção monetária por IPCA, INPC, IGP-M, SELIC, CDI e TR
- Comparação: À Vista vs Parcelado
- Simulação de investimento
- Interface moderna e responsiva

## Tecnologias

- **Backend:** Python 3.12 + Flask 2.3.0
- **Frontend:** React 18 + TailwindCSS 3
- **API:** Banco Central do Brasil (SGS)

## Deploy no Railway

1. Crie uma conta em [railway.app](https://railway.app)
2. Clique em "New Project" → "Deploy from GitHub repo"
3. Conecte seu repositório GitHub
4. Railway detectará automaticamente o Procfile e fará o deploy

## Variáveis de Ambiente

Nenhuma variável de ambiente é necessária. A aplicação usa a porta fornecida pelo Railway automaticamente.

## Desenvolvimento Local

```bash
pip install -r requirements.txt
python api_bcb.py
```

Acesse: http://localhost:5000

## Licença

Dados oficiais do Banco Central do Brasil.
