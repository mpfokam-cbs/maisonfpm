



from flask  import Flask, render_template, request, jsonify, redirect, url_for

import sqlite3, json, os, uuid
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "maisongen_secret_2024"

import json as _json
@app.template_filter("fromjson")
def fromjson_filter(s):
    try:
        return _json.loads(s) if isinstance(s, str) else s
    except:
        return []
DB_PATH  = "maisongen.db"
UPLOAD_FOLDER = os.path.join("static", "uploads")
ALLOWED_EXT   = {"png", "jpg", "jpeg", "svg", "webp"}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ══════════════════════════════════════════════
#  BASE DE DONNÉES
# ══════════════════════════════════════════════

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
  
    c.execute("""CREATE TABLE IF NOT EXISTS plans_manuels (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        nom         TEXT NOT NULL,
        surface     INTEGER NOT NULL,
        chambres    INTEGER NOT NULL,
        sdb         INTEGER NOT NULL,
        etages      INTEGER NOT NULL,
        style       TEXT NOT NULL,
        extras      TEXT DEFAULT '[]',
        image_path  TEXT NOT NULL,
        variante    TEXT DEFAULT 'classique',
        remarques   TEXT DEFAULT '',
        actif       INTEGER DEFAULT 1,
        cree_le     DATETIME DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.commit()
    conn.close()

def sauvegarder_projet(criteres, plans, source="gemini"):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""INSERT INTO projets
        (surface, chambres, sdb, etages, style, extras, plans_json, source)
        VALUES (?,?,?,?,?,?,?,?)""",
        (criteres["surface"], criteres["chambres"], criteres["sdb"],
         criteres["etages"], criteres["style"],
         json.dumps(criteres["extras"]),
         json.dumps(plans), source))
    pid = c.lastrowid
    conn.commit()
    conn.close()
    return pid

def get_projet(pid):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM projets WHERE id=?", (pid,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


#  RECHERCHE PAR SIMILARITÉ


def chercher_plans_similaires(criteres):
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    surface_min = criteres["surface"] - 20
    surface_max = criteres["surface"] + 20
    sdb_min     = max(1, criteres["sdb"] - 1)
    sdb_max     = criteres["sdb"] + 1

    c.execute("""
        SELECT * FROM plans_manuels
        WHERE actif    = 1
          AND etages   = ?
          AND style    = ?
          AND chambres = ?
          AND surface  BETWEEN ? AND ?
          AND sdb      BETWEEN ? AND ?
        ORDER BY ABS(surface - ?) ASC
        LIMIT 3
    """, (
        criteres["etages"], criteres["style"], criteres["chambres"],
        surface_min, surface_max, sdb_min, sdb_max, criteres["surface"]
    ))


    tous=c.fetchall()
    extras_demandes=set(criteres.get("extras", []))
    resultats=[]
    for row in tous:
        extra_plans=set(json.loads(row["extras"] or "[]"))
        if extras_demandes.issubset(extra_plans):
            resultats.append(dict(row))
    return resultats if resultats else None



def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXT

def get_all_plans_manuels():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM plans_manuels ORDER BY cree_le DESC")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]



@app.route("/")
def index():
    return render_template("index.html")

@app.route("/configurer")
def configurer():
    return render_template("configurer.html")

@app.route("/resultats/<int:pid>")
def resultats(pid):
    projet = get_projet(pid)
    if not projet:
        return "Projet introuvable", 404
    projet["extras"] = json.loads(projet["extras"])
    projet["plans"]  = json.loads(projet["plans_json"])
    return render_template("resultats.html", projet=projet)

@app.route("/api/generer", methods=["POST"])
def api_generer():
    data = request.get_json()
    criteres = {
        "surface":  int(data.get("surface",  100)),
        "chambres": int(data.get("chambres", 3)),
        "sdb":      int(data.get("sdb",      1)),
        "etages":   int(data.get("etages",   0)),
        "style":    data.get("style", "moderne"),
        "extras":   data.get("extras", [])
    }

    # ── Étape 1 : plans manuels admin ──
    plans_manuels = chercher_plans_similaires(criteres)
    if plans_manuels:
        plans_final = []
        for pm in plans_manuels:
            plans_final.append({
                "variante":   pm["variante"],
                "image_path": pm["image_path"],
                "remarques":  pm["remarques"],
                "nom":        pm["nom"],
                "pieces":     [],   
                "type":       "image"
            })

        pid = sauvegarder_projet(criteres, plans_final, source="bd_image")
        return jsonify({
            "succes":  True,
            "source":  "bd_image",
            "message": "Plans trouvés dans notre bibliothèque",
            "redirect": f"/resultats/{pid}"
        })

   
    if not plans_manuels:
        return jsonify({
        "succes":  False,
        "aucun_resultat": True,
        "erreur": "AUCUN PLAN CORRESPONDANT À VOS CRITÈRES N'A ÉTÉ TROUVÉ DANS NOTRE BASE DE DONNÉES"
    }), 404

  

@app.route("/admin")
def admin():
    plans = get_all_plans_manuels()
    return render_template("admin.html", plans=plans)

@app.route("/admin/ajouter", methods=["POST"])
def admin_ajouter():
    nom      = request.form.get("nom", "").strip()
    surface  = int(request.form.get("surface", 100))
    chambres = int(request.form.get("chambres", 3))
    sdb      = int(request.form.get("sdb", 1))
    etages   = int(request.form.get("etages", 0))
    style    = request.form.get("style", "moderne")
    variante = request.form.get("variante", "classique")
    remarques = request.form.get("remarques", "").strip()
    extras   = request.form.getlist("extras")

    if not nom:
        return jsonify({"succes": False, "erreur": "Nom obligatoire"}), 400

    fichier = request.files.get("image")
    if not fichier or not allowed_file(fichier.filename):
        return jsonify({"succes": False, "erreur": "Image requise (png/jpg/svg/webp)"}), 400

    ext      = fichier.filename.rsplit('.', 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    fichier.save(filepath)
    image_url = f"/static/uploads/{filename}"

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""INSERT INTO plans_manuels
        (nom, surface, chambres, sdb, etages, style, extras, image_path, variante, remarques)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (nom, surface, chambres, sdb, etages, style,
         json.dumps(extras), image_url, variante, remarques))
    conn.commit()
    conn.close()

    return jsonify({"succes": True, "message": f"Plan « {nom} » ajouté avec succès"})

@app.route("/admin/supprimer/<int:plan_id>", methods=["POST"])
def admin_supprimer(plan_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE plans_manuels SET actif=0 WHERE id=?", (plan_id,))
    conn.commit()
    conn.close()
    return jsonify({"succes": True})

@app.route("/admin/toggle/<int:plan_id>", methods=["POST"])
def admin_toggle(plan_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE plans_manuels SET actif = 1-actif WHERE id=?", (plan_id,))
    conn.commit()
    conn.close()
    return jsonify({"succes": True})

if __name__ == "__main__":
    init_db()
  
    app.run(host="0.0.0.0",port=5000,debug=True)
