import os, csv, io, sqlite3
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, make_response
from werkzeug.security import generate_password_hash, check_password_hash

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "peejf.db")
app = Flask(__name__)
# En ligne, les secrets doivent obligatoirement être définis dans les variables
# d'environnement de l'hébergeur. Aucun mot de passe par défaut n'est accepté.
DEPLOYED = os.environ.get("RENDER", "").lower() == "true" or os.environ.get("DEPLOYED", "").lower() == "true"
SECRET_KEY = os.environ.get("SECRET_KEY")
ADMIN_USER = os.environ.get("ADMIN_USER")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")
if DEPLOYED and not all([SECRET_KEY, ADMIN_USER, ADMIN_PASSWORD]):
    raise RuntimeError("Configurez SECRET_KEY, ADMIN_USER et ADMIN_PASSWORD dans les variables d'environnement.")
app.secret_key = SECRET_KEY or "local-development-key-change-before-deployment"
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=DEPLOYED)
DEMO_MODE = os.environ.get("DEMO_MODE", "true").lower() == "true"

REGIONS = ["Dakar", "Diourbel", "Fatick", "Kaffrine", "Kaolack", "Kédougou", "Kolda", "Louga", "Matam", "Saint-Louis", "Sédhiou", "Tambacounda", "Thiès", "Ziguinchor"]
DIPLOMES = ["Aucun diplôme", "CFEE", "BFEM", "CAP", "BEP", "BT", "Baccalauréat", "BTS", "DUT", "Licence", "Master", "Doctorat", "Autre"]
NIVEAUX = ["Aucun niveau", "Préscolaire", "Élémentaire", "Moyen", "Secondaire", "Supérieur", "Formation professionnelle", "Alphabétisation", "Autre"]
FORM_OPTIONS = {"regions": REGIONS, "diplomes": DIPLOMES, "niveaux": NIVEAUX}

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
            nom TEXT NOT NULL, prenom TEXT NOT NULL, sexe TEXT, naissance TEXT,
            telephone TEXT NOT NULL, email TEXT, adresse TEXT, quartier TEXT,
            region TEXT, departement TEXT, diplome TEXT, situation TEXT, niveau TEXT, domaine TEXT, besoin TEXT, projet TEXT,
            statut TEXT DEFAULT 'Nouveau', conseiller TEXT DEFAULT '', notes TEXT DEFAULT ''
        )""")
        # Ajoute les nouveaux champs sans effacer les dossiers déjà enregistrés.
        existing = {row["name"] for row in con.execute("PRAGMA table_info(users)").fetchall()}
        for column in ("region", "departement", "diplome"):
            if column not in existing:
                con.execute(f"ALTER TABLE users ADD COLUMN {column} TEXT")
        con.execute("""CREATE TABLE IF NOT EXISTS admins (
            username TEXT PRIMARY KEY, password_hash TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS opportunities (
            id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
            titre TEXT NOT NULL, type TEXT NOT NULL, organisme TEXT DEFAULT '',
            description TEXT DEFAULT '', date_limite TEXT DEFAULT '', contact TEXT DEFAULT '',
            statut TEXT DEFAULT 'Active'
        )""")
        if ADMIN_USER and ADMIN_PASSWORD:
            row = con.execute("SELECT username FROM admins WHERE username=?", (ADMIN_USER,)).fetchone()
            if not row:
                con.execute("INSERT INTO admins(username,password_hash) VALUES(?,?)",
                            (ADMIN_USER, generate_password_hash(ADMIN_PASSWORD)))

init_db()

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/inscription", methods=["GET", "POST"])
def inscription():
    if request.method == "POST":
        if DEMO_MODE:
            flash("Démonstration : les inscriptions sont temporairement désactivées.", "error")
            return redirect(url_for("inscription"))
        f = request.form
        required = ["nom", "prenom", "telephone"]
        if any(not f.get(k, "").strip() for k in required):
            flash("Veuillez renseigner le nom, le prénom et le téléphone.", "error")
            return render_template("form.html", form=f, **FORM_OPTIONS)
        with db() as con:
            con.execute("""INSERT INTO users(created_at,nom,prenom,sexe,naissance,telephone,email,
                adresse,quartier,region,departement,diplome,situation,niveau,domaine,besoin,projet)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (datetime.now().strftime("%Y-%m-%d %H:%M"), f["nom"].strip(), f["prenom"].strip(),
                 f.get("sexe"), f.get("naissance"), f["telephone"].strip(), f.get("email"),
                 f.get("adresse"), f.get("quartier"), f.get("region"), f.get("departement"),
                 f.get("diplome"), f.get("situation"), f.get("niveau"), f.get("domaine"),
                 f.get("besoin"), f.get("projet")))
        return render_template("success.html")
    return render_template("form.html", form={}, **FORM_OPTIONS)

@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        with db() as con:
            row = con.execute("SELECT * FROM admins WHERE username=?", (request.form.get("username",""),)).fetchone()
        if row and check_password_hash(row["password_hash"], request.form.get("password","")):
            session["admin"] = row["username"]
            return redirect(url_for("dashboard"))
        flash("Identifiants incorrects.", "error")
    return render_template("login.html")

@app.route("/admin/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/admin")
@login_required
def dashboard():
    with db() as con:
        total = con.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        new = con.execute("SELECT COUNT(*) n FROM users WHERE statut='Nouveau'").fetchone()["n"]
        supported = con.execute("SELECT COUNT(*) n FROM users WHERE statut='En accompagnement'").fetchone()["n"]
        inserted = con.execute("SELECT COUNT(*) n FROM users WHERE statut='Inséré'").fetchone()["n"]
        women = con.execute("SELECT COUNT(*) n FROM users WHERE sexe='Femme'").fetchone()["n"]
        youth = con.execute("SELECT COUNT(*) n FROM users WHERE situation='Jeune'").fetchone()["n"]
        recent = con.execute("SELECT * FROM users ORDER BY id DESC LIMIT 8").fetchall()
    return render_template("dashboard.html", total=total, new=new, supported=supported,
                           inserted=inserted, women=women, youth=youth, recent=recent)

@app.route("/admin/usagers")
@login_required
def usagers():
    q = request.args.get("q","").strip()
    with db() as con:
        if q:
            rows = con.execute("""SELECT * FROM users WHERE nom LIKE ? OR prenom LIKE ?
                OR telephone LIKE ? ORDER BY id DESC""", tuple([f"%{q}%"]*3)).fetchall()
        else:
            rows = con.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    return render_template("users.html", rows=rows, q=q)

@app.route("/admin/usager/<int:uid>", methods=["GET","POST"])
@login_required
def suivi(uid):
    with db() as con:
        if request.method == "POST":
            con.execute("UPDATE users SET statut=?, conseiller=?, notes=? WHERE id=?",
                        (request.form.get("statut"), request.form.get("conseiller",""),
                         request.form.get("notes",""), uid))
            flash("Suivi mis à jour.", "success")
            return redirect(url_for("suivi", uid=uid))
        user = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not user:
        return "Usager introuvable", 404
    return render_template("followup.html", user=user)

@app.route("/admin/usager/<int:uid>/imprimer")
@login_required
def print_user(uid):
    with db() as con:
        user = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not user:
        return "Usager introuvable", 404
    return render_template("print_user.html", user=user)

@app.route("/admin/opportunites", methods=["GET", "POST"])
@login_required
def opportunities():
    with db() as con:
        if request.method == "POST":
            f = request.form
            if f.get("titre", "").strip():
                con.execute("""INSERT INTO opportunities(created_at,titre,type,organisme,description,date_limite,contact,statut)
                    VALUES(?,?,?,?,?,?,?,?)""", (datetime.now().strftime("%Y-%m-%d %H:%M"), f["titre"].strip(),
                    f.get("type", "Emploi"), f.get("organisme", ""), f.get("description", ""),
                    f.get("date_limite", ""), f.get("contact", ""), f.get("statut", "Active")))
                flash("Opportunité enregistrée.", "success")
            else:
                flash("Le titre de l'opportunité est obligatoire.", "error")
            return redirect(url_for("opportunities"))
        rows = con.execute("SELECT * FROM opportunities ORDER BY id DESC").fetchall()
    return render_template("opportunities.html", rows=rows)

@app.route("/admin/opportunite/<int:oid>/statut", methods=["POST"])
@login_required
def opportunity_status(oid):
    statut = request.form.get("statut", "Active")
    if statut not in ["Active", "Clôturée"]:
        statut = "Active"
    with db() as con:
        con.execute("UPDATE opportunities SET statut=? WHERE id=?", (statut, oid))
    flash("Statut de l'opportunité mis à jour.", "success")
    return redirect(url_for("opportunities"))

@app.route("/admin/rapports")
@login_required
def reports():
    mois = request.args.get("mois", datetime.now().strftime("%Y-%m"))
    if len(mois) != 7 or mois[4] != "-" or not mois[:4].isdigit() or not mois[5:].isdigit():
        mois = datetime.now().strftime("%Y-%m")
    with db() as con:
        total = con.execute("SELECT COUNT(*) n FROM users WHERE substr(created_at,1,7)=?", (mois,)).fetchone()["n"]
        women = con.execute("SELECT COUNT(*) n FROM users WHERE substr(created_at,1,7)=? AND sexe='Femme'", (mois,)).fetchone()["n"]
        youth = con.execute("SELECT COUNT(*) n FROM users WHERE substr(created_at,1,7)=? AND situation='Jeune'", (mois,)).fetchone()["n"]
        rows = con.execute("SELECT statut, COUNT(*) n FROM users WHERE substr(created_at,1,7)=? GROUP BY statut ORDER BY statut", (mois,)).fetchall()
        opps = con.execute("SELECT COUNT(*) n FROM opportunities WHERE substr(created_at,1,7)=?", (mois,)).fetchone()["n"]
    return render_template("reports.html", mois=mois, total=total, women=women, youth=youth, rows=rows, opps=opps)

@app.route("/admin/export")
@login_required
def export():
    with db() as con:
        rows = con.execute("SELECT * FROM users ORDER BY id").fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(rows[0].keys() if rows else ["id","created_at","nom","prenom","telephone"])
    for row in rows:
        writer.writerow(list(row))
    response = make_response("\\ufeff" + output.getvalue())
    response.headers["Content-Disposition"] = "attachment; filename=base_usagers_peejf.csv"
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    return response

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)
