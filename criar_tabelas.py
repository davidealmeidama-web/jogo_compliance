import psycopg2

try:
    conn = psycopg2.connect(
        host="localhost",
        database="jogo_compliance",
        user="postgres",
        password="D@v.n&c007"
    )
    cur = conn.cursor()

    # Tabela de usuários
    cur.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id SERIAL PRIMARY KEY,
            nome TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            senha TEXT NOT NULL,
            pontuacao INTEGER DEFAULT 0
        );
    """)

    # Tabela de perguntas
    cur.execute("""
        CREATE TABLE IF NOT EXISTS perguntas (
            id SERIAL PRIMARY KEY,
            enunciado TEXT NOT NULL,
            alternativa_a TEXT,
            alternativa_b TEXT,
            alternativa_c TEXT,
            correta TEXT NOT NULL
        );
    """)

    # Tabela de desafios
    cur.execute("""
        CREATE TABLE IF NOT EXISTS desafios (
            id SERIAL PRIMARY KEY,
            desafiante_id INTEGER REFERENCES usuarios(id),
            desafiado_id INTEGER REFERENCES usuarios(id),
            status TEXT DEFAULT 'pendente',
            pontuacao_desafiante INTEGER,
            pontuacao_desafiado INTEGER
        );
    """)

    conn.commit()
    cur.close()
    conn.close()
    print("Tabelas criadas com sucesso!")

except Exception as e:
    print("Erro ao criar tabelas:", e)