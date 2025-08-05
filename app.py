from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import psycopg2
import hashlib
import unicodedata

app = Flask(__name__)
app.secret_key = 'chave_secreta_segura'  # chave forte e única

# Função para conectar ao banco PostgreSQL
def conectar():
    return psycopg2.connect(
        host="localhost",
        database="jogo_compliance",
        user="postgres",
        password="D@v.n&c007"
    )
    
# Função para remover acentos
def remover_acentos(texto):
    return ''.join(
        c for c in unicodedata.normalize('NFD', texto)
        if unicodedata.category(c) != 'Mn'
    )
    
# Gera hash da senha
def hash_senha(senha):
    return hashlib.sha256(senha.encode()).hexdigest()

# Página inicial
@app.route('/')
def home():
    return render_template('index.html', user_name=session.get('user_name'))

# Registro de novo usuário
@app.route('/registro', methods=['GET', 'POST'])
def registro():
    if request.method == 'POST':
        nome = request.form['nome']
        email = request.form['email']
        senha = request.form['senha']
        senha_hash = hash_senha(senha)

        try:
            conn = conectar()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO usuarios (nome, email, senha)
                VALUES (%s, %s, %s)
            """, (nome, email, senha_hash))
            conn.commit()
            cur.close()
            conn.close()
            return redirect(url_for('login'))
        except Exception as e:
            return f"Erro ao registrar: {e}"

    return render_template('registro.html')

@app.route('/perfil')
def perfil():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    conn = conectar()
    cur = conn.cursor()

    cur.execute("SELECT nome, personagem FROM usuarios WHERE id = %s", (user_id,))
    nome, personagem = cur.fetchone()

    if personagem is None:
        personagem = 'padrao'  # Garante imagem padrão se o campo for NULL

    cur.execute("SELECT id FROM usuarios ORDER BY pontuacao DESC")
    ranking_lista = [row[0] for row in cur.fetchall()]
    ranking = ranking_lista.index(user_id) + 1 if user_id in ranking_lista else "N/A"

    cur.execute("SELECT COUNT(*) FROM historico WHERE usuario_id = %s AND correto = TRUE", (user_id,))
    acertos_gerais = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM historico WHERE usuario_id = %s AND correto = FALSE", (user_id,))
    erros_gerais = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM historico WHERE usuario_id = %s AND correto = TRUE AND desafio_id IS NOT NULL", (user_id,))
    acertos_desafios = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM historico WHERE usuario_id = %s AND correto = FALSE AND desafio_id IS NOT NULL", (user_id,))
    erros_desafios = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM desafios WHERE vencedor_id = %s", (user_id,))
    desafios_ganhos = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM desafios WHERE status = 'finalizado' AND vencedor_id != %s AND (desafiador_id = %s OR desafiado_id = %s)", (user_id, user_id, user_id))
    desafios_perdidos = cur.fetchone()[0]

    cur.close()
    conn.close()

    return render_template('perfil.html',
        nome_usuario=nome,
        personagem=personagem,
        ranking=ranking,
        acertos_gerais=acertos_gerais,
        erros_gerais=erros_gerais,
        acertos_desafios=acertos_desafios,
        erros_desafios=erros_desafios,
        desafios_ganhos=desafios_ganhos,
        desafios_perdidos=desafios_perdidos
    )

# Tela de escolha de personagem
@app.route('/personagem', methods=['GET', 'POST'])
def escolher_personagem():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    personagens_disponiveis = [
        "personagem1.png",
        "personagem2.png",
        "personagem3.png"
    ]  # essas imagens devem estar em /static/personagens/

    if request.method == 'POST':
        personagem_escolhido = request.form.get('personagem')
        conn = conectar()
        cur = conn.cursor()
        cur.execute("UPDATE usuarios SET personagem = %s WHERE id = %s", (personagem_escolhido, session['user_id']))
        conn.commit()
        cur.close()
        conn.close()
        flash("Personagem atualizado com sucesso!")
        return redirect(url_for('perfil'))

    return render_template('personagem.html', personagens=personagens_disponiveis)

# Editar personagem
@app.route('/editar_personagem', methods=['GET', 'POST'])
def editar_personagem():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        personagem = request.form['personagem']
        conn = conectar()
        cur = conn.cursor()
        cur.execute("UPDATE usuarios SET personagem = %s WHERE id = %s", (personagem, session['user_id']))
        conn.commit()
        cur.close()
        conn.close()
        return redirect(url_for('perfil'))

    return render_template('editar_personagem.html')

# Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        senha = request.form['senha']
        senha_hash = hash_senha(senha)

        try:
            conn = conectar()
            cur = conn.cursor()
            cur.execute("SELECT id, nome FROM usuarios WHERE email=%s AND senha=%s", (email, senha_hash))
            usuario = cur.fetchone()
            cur.close()
            conn.close()

            if usuario:
                session['user_id'] = usuario[0]
                session['user_name'] = usuario[1]
                return redirect(url_for('home'))
            else:
                return "Usuário ou senha inválidos."
        except Exception as e:
            return f"Erro ao fazer login: {e}"

    return render_template('login.html')

# Logout
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

# Página do quiz
@app.route('/quiz', methods=['GET', 'POST'])
def quiz():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    desafio_id = request.args.get('desafio')  # pode ser None
    resultado = None
    cor_resultado = None
    aviso = None
    VITORIA_PONTOS = 20

    try:
        conn = conectar()
        cur = conn.cursor()

        # Buscar nome e pontuação atual do usuário
        cur.execute("SELECT pontuacao, nome FROM usuarios WHERE id = %s", (user_id,))
        pontuacao, nome = cur.fetchone()

        nome_desafiador = nome_desafiado = ""
        desafiador_id = desafiado_id_db = vez_atual = None
        pts_desafiador = pts_desafiado = 0

        if desafio_id:
            desafio_id = int(desafio_id)
            cur.execute("""
                SELECT desafiador_id, desafiado_id, pontuacao_desafiador, pontuacao_desafiado, status, vez_atual
                FROM desafios WHERE id = %s
            """, (desafio_id,))
            desafio = cur.fetchone()

            if not desafio:
                return "Desafio não encontrado."

            desafiador_id, desafiado_id_db, pts_desafiador, pts_desafiado, status, vez_atual = desafio

            # Corrige valores None
            pts_desafiador = pts_desafiador or 0
            pts_desafiado = pts_desafiado or 0

            if status == 'finalizado':
                vencedor = "Empate"
                if pts_desafiador > pts_desafiado:
                    vencedor = "Desafiante"
                elif pts_desafiado > pts_desafiador:
                    vencedor = "Desafiado"
                return f"🏁 Desafio finalizado! Vencedor: {vencedor}"

            if user_id != vez_atual:
                aviso = "⏳ Aguarde sua vez. O outro jogador está respondendo."
            else:
                if request.method == 'POST':
                    pergunta_id = int(request.form['pergunta_id'])
                    resposta = request.form['resposta']

                    # Buscar a resposta correta
                    cur.execute("SELECT correta FROM perguntas WHERE id=%s", (pergunta_id,))
                    correta = cur.fetchone()[0]

                    if resposta == correta:
                        resultado = "✅ Resposta correta!"
                        cor_resultado = "green"
                        if user_id == desafiador_id:
                            pts_desafiador += 1
                        else:
                            pts_desafiado += 1
                    else:
                        resultado = f"❌ Resposta incorreta. A correta era: {correta}"
                        cor_resultado = "red"
                        vez_atual = desafiado_id_db if user_id == desafiador_id else desafiador_id

                    # Verifica se alguém venceu
                    vencedor_id = None
                    status_update = status
                    if pts_desafiador >= VITORIA_PONTOS:
                        vencedor_id = desafiador_id
                        status_update = 'finalizado'
                    elif pts_desafiado >= VITORIA_PONTOS:
                        vencedor_id = desafiado_id_db
                        status_update = 'finalizado'

                    # Atualizar desafio
                    cur.execute("""
                        UPDATE desafios
                        SET pontuacao_desafiador = %s,
                            pontuacao_desafiado = %s,
                            status = %s,
                            vencedor_id = %s,
                            vez_atual = %s
                        WHERE id = %s
                    """, (
                        pts_desafiador,
                        pts_desafiado,
                        status_update,
                        vencedor_id,
                        vez_atual,
                        desafio_id
                    ))
                    conn.commit()

            # Buscar nomes dos jogadores para o placar
            cur.execute("SELECT nome FROM usuarios WHERE id = %s", (desafiador_id,))
            nome_desafiador = cur.fetchone()[0]
            cur.execute("SELECT nome FROM usuarios WHERE id = %s", (desafiado_id_db,))
            nome_desafiado = cur.fetchone()[0]

        elif request.method == 'POST':
            # Quiz normal, sem desafio
            pergunta_id = int(request.form['pergunta_id'])
            resposta = request.form['resposta']
            cur.execute("SELECT correta FROM perguntas WHERE id=%s", (pergunta_id,))
            correta = cur.fetchone()[0]

            if resposta == correta:
                cur.execute("UPDATE usuarios SET pontuacao = pontuacao + 1 WHERE id=%s", (user_id,))
                conn.commit()
                resultado = "✅ Resposta correta!"
                cor_resultado = "green"
                pontuacao += 1
            else:
                resultado = f"❌ Resposta incorreta. A correta era: {correta}"
                cor_resultado = "red"

        # Buscar nova pergunta
        cur.execute("""
            SELECT id, enunciado, alternativa_a, alternativa_b, alternativa_c, alternativa_d
            FROM perguntas
            ORDER BY RANDOM()
            LIMIT 1
        """)
        pergunta = cur.fetchone()
        cur.close()
        conn.close()

        if pergunta:
            pergunta_dict = {
                'id': pergunta[0],
                'enunciado': pergunta[1],
                'alternativa_a': pergunta[2],
                'alternativa_b': pergunta[3],
                'alternativa_c': pergunta[4],
                'alternativa_d': pergunta[5],
            }
            return render_template(
                'quiz.html',
                pergunta=pergunta_dict,
                resultado=resultado,
                cor_resultado=cor_resultado,
                pontuacao=pontuacao,
                nome_usuario=nome,
                desafio_id=desafio_id,
                aviso=aviso,
                nome_desafiador=nome_desafiador,
                nome_desafiado=nome_desafiado,
                pts_desafiador=pts_desafiador,
                pts_desafiado=pts_desafiado,
                vez_atual=vez_atual,
                desafiador_id=desafiador_id,
                desafiado_id=desafiado_id_db
            )
        else:
            return "Nenhuma pergunta disponível."

    except Exception as e:
        return f"Erro no quiz: {e}"

# Página de desafiar
@app.route('/desafiar')
def desafiar():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']

    try:
        conn = conectar()
        cur = conn.cursor()

        cur.execute("""
            SELECT u.id, u.nome, u.personagem,
                COALESCE((SELECT COUNT(*) FROM desafios d WHERE d.vencedor_id = u.id), 0) AS desafios_ganhos
            FROM usuarios u
            WHERE u.id != %s
            ORDER BY u.nome
        """, (user_id,))
        usuarios = cur.fetchall()

        cur.close()
        conn.close()

        return render_template('desafiar.html', usuarios=usuarios)
    except Exception as e:
        return f"Erro ao carregar usuários: {e}"


# Criar desafio
@app.route('/criar_desafio', methods=['POST'])
def criar_desafio():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    desafiador_id = session['user_id']
    desafiado_id = request.form.get('desafiado_id')

    try:
        conn = conectar()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO desafios (desafiador_id, desafiado_id, vez_atual)
            VALUES (%s, %s, %s)
            RETURNING id
        """, (desafiador_id, desafiado_id, desafiador_id))
        desafio_id = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()

        return redirect(url_for('quiz', desafio=desafio_id))
    except Exception as e:
        return f"Erro ao criar desafio: {e}"
        
# Ver meus desafios recebidos
@app.route('/meus_desafios')
def meus_desafios():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    try:
        user_id = session['user_id']
        conn = conectar()
        cur = conn.cursor()

        # Desafios pendentes (aguardando aceite)
        cur.execute("""
            SELECT 
                d.id,
                u.id,
                u.nome,
                u.personagem,
                (SELECT COUNT(*) FROM desafios WHERE vencedor_id = u.id) AS desafios_ganhos
            FROM desafios d
            JOIN usuarios u ON u.id = d.desafiador_id
            WHERE d.desafiado_id = %s AND d.status = 'pendente'
        """, (user_id,))
        pendentes_raw = cur.fetchall()
        desafios_pendentes = []
        for row in pendentes_raw:
            desafios_pendentes.append({
                'id': row[0],
                'desafiador_id': row[1],
                'nome_desafiador': row[2],
                'personagem_desafiador': row[3] or 'padrao',
                'desafios_ganhos': row[4]
            })
        # Desafios ativos (já aceitos)
        cur.execute("""
            SELECT 
                d.id,
                u1.id AS desafiador_id, u1.nome AS nome_desafiador, u1.personagem AS personagem_desafiador,
                u2.id AS desafiado_id, u2.nome AS nome_desafiado, u2.personagem AS personagem_desafiado,
                d.pontuacao_desafiador, d.pontuacao_desafiado,
                d.vez_atual
            FROM desafios d
            JOIN usuarios u1 ON u1.id = d.desafiador_id
            JOIN usuarios u2 ON u2.id = d.desafiado_id
            WHERE d.status = 'ativo' AND (d.desafiador_id = %s OR d.desafiado_id = %s)
        """, (user_id, user_id))
        ativos_raw = cur.fetchall()

        desafios_ativos = []
        for row in ativos_raw:
            (desafio_id, desafiador_id, nome_desafiador, personagem_desafiador, desafiado_id, nome_desafiado, personagem_desafiado,
             pts_desafiador, pts_desafiado, vez_atual) = row

            # Obter nome do usuário que tem a vez
            cur.execute("SELECT nome FROM usuarios WHERE id = %s", (vez_atual,))
            nome_vez_atual = cur.fetchone()[0]

            desafios_ativos.append({
                'id': desafio_id,
                'nome_desafiador': nome_desafiador,
                'personagem_desafiador': personagem_desafiador or 'padrao',
                'nome_desafiado': nome_desafiado,
                'personagem_desafiado': personagem_desafiado or 'padrao',
                'pontuacao_desafiador': pts_desafiador,
                'pontuacao_desafiado': pts_desafiado,
                'vez_atual': vez_atual,
                'nome_vez_atual': nome_vez_atual
            })

        cur.close()
        conn.close()

        return render_template(
            'meus_desafios.html',
            desafios_pendentes=desafios_pendentes,
            desafios_ativos=desafios_ativos,
            user_id=user_id
        )
    except Exception as e:
        return f"Erro ao buscar desafios: {e}"

# Aceitar desafio
@app.route('/aceitar_desafio/<int:desafio_id>')
def aceitar_desafio(desafio_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    try:
        conn = conectar()
        cur = conn.cursor()
        cur.execute("""
            UPDATE desafios
            SET status = 'ativo'
            WHERE id = %s AND desafiado_id = %s
        """, (desafio_id, session['user_id']))
        conn.commit()
        cur.close()
        conn.close()
        return redirect(url_for('quiz', desafio=desafio_id))
    except Exception as e:
        return f"Erro ao aceitar desafio: {e}"

# Recusar desafio
@app.route('/recusar_desafio/<int:desafio_id>')
def recusar_desafio(desafio_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    try:
        conn = conectar()
        cur = conn.cursor()
        cur.execute("""
            UPDATE desafios
            SET status = 'recusado'
            WHERE id = %s AND desafiado_id = %s
        """, (desafio_id, session['user_id']))
        conn.commit()
        cur.close()
        conn.close()
        return redirect(url_for('meus_desafios'))
    except Exception as e:
        return f"Erro ao recusar desafio: {e}"

# Ranking
@app.route('/ranking')
def ranking():
    try:
        conn = conectar()
        cur = conn.cursor()
        cur.execute("""
            SELECT nome, pontuacao, personagem
            FROM usuarios
            ORDER BY pontuacao DESC, nome ASC
            LIMIT 10
            """)
        jogadores = cur.fetchall()
        cur.close()
        conn.close()
        return render_template('ranking.html', jogadores=jogadores)
    except Exception as e:
        return f"Erro ao carregar ranking: {e}"

# Rota para o manual do jogador
@app.route('/manual')
def manual():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('manual.html')   

# Rota para o wordle
@app.route('/acerta-palavra')
def acerta_palavra():
    return render_template('acerta_palavra.html')

@app.route('/acerta-palavra/iniciar', methods=['GET'])
def acerta_palavra_iniciar():
    try:
        conn = conectar()
        cur = conn.cursor()
        cur.execute("SELECT texto, descricao FROM palavras ORDER BY RANDOM() LIMIT 1")
        row = cur.fetchone()
        palavra = row[0].upper()
        descricao = row[1]
        cur.close()
        conn.close()

        session['palavra_correta'] = palavra
        session['descricao'] = descricao

        return jsonify({"tamanho": len(palavra)})
    except Exception as e:
        return jsonify({"erro": str(e)}), 500

@app.route('/acerta-palavra/tentar', methods=['POST'])
def acerta_palavra_tentar():
    try:
        dados = request.get_json()
        tentativa = dados.get('tentativa', '').upper()

        palavra_correta = session.get('palavra_correta')
        descricao = session.get('descricao')

        if not palavra_correta:
            return jsonify({"erro": "Jogo não iniciado ou sessão expirada."}), 400

        palavra_lista_original = list(palavra_correta)
        tentativa_lista_original = list(tentativa)

        palavra_lista = list(remover_acentos(palavra_correta.upper()))
        tentativa_lista = list(remover_acentos(tentativa))

        if len(tentativa_lista) != len(palavra_lista):
            return jsonify({"erro": "Tamanho da tentativa incorreto."}), 400

        status_letras = ['ausente'] * len(tentativa)

        for i in range(len(tentativa)):
            if tentativa_lista[i] == palavra_lista[i]:
                status_letras[i] = 'correta'
                palavra_lista[i] = None

        for i in range(len(tentativa)):
            if status_letras[i] == 'ausente' and tentativa_lista[i] in palavra_lista:
                status_letras[i] = 'presente'
                palavra_lista[palavra_lista.index(tentativa_lista[i])] = None

        resultado = []
        for i in range(len(tentativa)):
            resultado.append({
                "letra": tentativa_lista_original[i],  # CORRETO: letra digitada na tentativa
                "status": status_letras[i]
            })

        acertou = all(s == 'correta' for s in status_letras)

        return jsonify({
            "resultado": resultado,
            "acertou": acertou,
            "palavra_correta": palavra_correta,
            "descricao": descricao
        })

    except Exception as e:
        return jsonify({"erro": str(e)}), 500

# Iniciar o servidor
if __name__ == '__main__':
    app.run(debug=True)
