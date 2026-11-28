import os, sqlite3, secrets, math
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from werkzeug.security import generate_password_hash, check_password_hash

BASE=os.path.dirname(os.path.abspath(__file__))
DB=os.path.join(BASE,"mtaaconnect.db")
app=Flask(__name__)
app.secret_key=os.environ.get("SECRET_KEY",secrets.token_hex(32))

COUNTIES="Baringo Bomet Bungoma Busia Elgeyo-Marakwet Embu Garissa Homa-Bay Isiolo Kajiado Kakamega Kericho Kiambu Kilifi Kirinyaga Kisii Kisumu Kitui Kwale Laikipia Lamu Machakos Makueni Mandera Marsabit Meru Migori Mombasa Murang'a Nairobi Nakuru Nandi Narok Nyamira Nyandarua Nyeri Samburu Siaya Taita-Taveta Tana-River Tharaka-Nithi Trans-Nzoia Turkana Uasin-Gishu Vihiga Wajir West-Pokot".split()
COUNTIES=[x.replace("-"," ") for x in COUNTIES]
CATEGORIES=["Plumber","Electrician","Carpenter","Mechanic","Computer & Phone Technician","Mason","Painter","Cleaner","Gardener","Barber & Hairdresser","Moving & Delivery","Other"]

def connect():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def setup():
    c=connect()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT,email TEXT UNIQUE,phone TEXT,password TEXT,role TEXT DEFAULT 'customer');
    CREATE TABLE IF NOT EXISTS fundis(id INTEGER PRIMARY KEY,user_id INTEGER UNIQUE,business TEXT,category TEXT,county TEXT,town TEXT,description TEXT,price TEXT,whatsapp TEXT,lat REAL,lng REAL,verified INTEGER DEFAULT 0,active INTEGER DEFAULT 1,featured INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY,customer_id INTEGER,fundi_id INTEGER,details TEXT,status TEXT DEFAULT 'pending',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY,customer_id INTEGER,fundi_id INTEGER,booking_id INTEGER UNIQUE,rating INTEGER,comment TEXT);
    CREATE TABLE IF NOT EXISTS ads(id INTEGER PRIMARY KEY,business TEXT,phone TEXT,county TEXT,message TEXT,active INTEGER DEFAULT 1);
    """)
    if not c.execute("SELECT id FROM users WHERE email='admin@mtaaconnect.local'").fetchone():
        c.execute("INSERT INTO users(name,email,phone,password,role) VALUES(?,?,?,?,?)",("MtaaConnect Admin","admin@mtaaconnect.local","+254700000000",generate_password_hash("ChangeMe123!"),"admin"))
    c.commit(); c.close()
setup()

def login_required(fn):
    @wraps(fn)
    def wrap(*a,**kw):
        if not session.get("uid"): return redirect(url_for("login"))
        return fn(*a,**kw)
    return wrap
def admin_required(fn):
    @wraps(fn)
    def wrap(*a,**kw):
        if session.get("role")!="admin": abort(403)
        return fn(*a,**kw)
    return wrap
@app.context_processor
def shared(): return {"counties":COUNTIES,"categories":CATEGORIES,"user":session.get("name"),"role":session.get("role")}
@app.route("/")
def home():
    county=request.args.get("county",""); town=request.args.get("town",""); cat=request.args.get("category",""); q=request.args.get("q","")
    c=connect()
    sql="""SELECT f.*,u.name,COALESCE(AVG(r.rating),0) rating,COUNT(r.id) reviews
    FROM fundis f JOIN users u ON u.id=f.user_id LEFT JOIN reviews r ON r.fundi_id=f.id
    WHERE f.verified=1 AND f.active=1"""
    args=[]
    for col,val in [("county",county),("category",cat)]:
        if val: sql+=f" AND f.{col}=?"; args.append(val)
    if town: sql+=" AND lower(f.town) LIKE lower(?)"; args.append("%"+town+"%")
    if q: sql+=" AND (lower(f.business) LIKE lower(?) OR lower(f.description) LIKE lower(?) OR lower(f.category) LIKE lower(?))"; args.extend(["%"+q+"%"]*3)
    sql+=" GROUP BY f.id ORDER BY f.featured DESC,rating DESC"
    rows=c.execute(sql,args).fetchall(); ads=c.execute("SELECT * FROM ads WHERE active=1 LIMIT 4").fetchall(); c.close()
    return render_template("home.html",fundis=rows,ads=ads,filters={"county":county,"town":town,"category":cat,"q":q})
@app.route("/register",methods=["GET","POST"])
def register():
    if request.method=="POST":
        name=request.form.get("name","").strip(); email=request.form.get("email","").strip().lower(); phone=request.form.get("phone","").strip(); pw=request.form.get("password","")
        if not name or not email or not phone or len(pw)<8: flash("Complete all fields. Password must be at least 8 characters.","error")
        else:
            c=connect()
            try:
                c.execute("INSERT INTO users(name,email,phone,password) VALUES(?,?,?,?)",(name,email,phone,generate_password_hash(pw))); c.commit()
                u=c.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone(); session.update(uid=u["id"],name=u["name"],role=u["role"]); c.close()
                flash("Account created.","success"); return redirect(url_for("home"))
            except sqlite3.IntegrityError: c.close(); flash("Email already registered.","error")
    return render_template("register.html")
@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        c=connect(); u=c.execute("SELECT * FROM users WHERE email=?",(request.form.get("email","").lower().strip(),)).fetchone(); c.close()
        if u and check_password_hash(u["password"],request.form.get("password","")):
            session.clear(); session.update(uid=u["id"],name=u["name"],role=u["role"]); return redirect(url_for("home"))
        flash("Incorrect email or password.","error")
    return render_template("login.html")
@app.route("/logout")
def logout(): session.clear(); return redirect(url_for("home"))
@app.route("/fundi/register",methods=["GET","POST"])
@login_required
def fundi_register():
    c=connect(); old=c.execute("SELECT * FROM fundis WHERE user_id=?",(session["uid"],)).fetchone(); c.close()
    if request.method=="POST":
        keys=["business","category","county","town","description","price","whatsapp"]
        vals=[request.form.get(k,"").strip() for k in keys]
        if not all(vals[i] for i in [0,1,2,3,4,6]): flash("Please fill in all required fields.","error")
        else:
            lat=request.form.get("lat") or None; lng=request.form.get("lng") or None; c=connect()
            if old: c.execute("UPDATE fundis SET business=?,category=?,county=?,town=?,description=?,price=?,whatsapp=?,lat=?,lng=?,verified=0 WHERE user_id=?",(*vals,lat,lng,session["uid"]))
            else: c.execute("INSERT INTO fundis(business,category,county,town,description,price,whatsapp,lat,lng,user_id) VALUES(?,?,?,?,?,?,?,?,?,?)",(*vals,lat,lng,session["uid"]))
            c.commit(); c.close(); flash("Profile submitted. It will be visible after admin verification.","success"); return redirect(url_for("home"))
    return render_template("fundi_form.html",old=old)
@app.route("/fundi/<int:fid>")
def profile(fid):
    c=connect(); f=c.execute("""SELECT f.*,u.name,COALESCE(AVG(r.rating),0) rating,COUNT(r.id) reviews FROM fundis f JOIN users u ON u.id=f.user_id LEFT JOIN reviews r ON r.fundi_id=f.id WHERE f.id=? AND f.verified=1 AND f.active=1 GROUP BY f.id""",(fid,)).fetchone()
    reviews=c.execute("SELECT r.*,u.name reviewer FROM reviews r JOIN users u ON u.id=r.customer_id WHERE r.fundi_id=?",(fid,)).fetchall(); c.close()
    if not f: abort(404)
    return render_template("profile.html",f=f,reviews=reviews)
@app.route("/book/<int:fid>",methods=["POST"])
@login_required
def book(fid):
    details=request.form.get("details","").strip()
    if len(details)<5: flash("Please describe the job.","error"); return redirect(url_for("profile",fid=fid))
    c=connect(); exists=c.execute("SELECT id FROM fundis WHERE id=? AND verified=1 AND active=1",(fid,)).fetchone()
    if not exists: c.close(); abort(404)
    c.execute("INSERT INTO bookings(customer_id,fundi_id,details) VALUES(?,?,?)",(session["uid"],fid,details)); c.commit(); c.close()
    flash("Booking request sent. Confirm the job and price with the fundi.","success"); return redirect(url_for("bookings"))
@app.route("/bookings")
@login_required
def bookings():
    c=connect(); rows=c.execute("SELECT b.*,f.business,f.whatsapp,f.category,f.town FROM bookings b JOIN fundis f ON f.id=b.fundi_id WHERE b.customer_id=? ORDER BY b.id DESC",(session["uid"],)).fetchall(); c.close()
    return render_template("bookings.html",rows=rows)
@app.route("/review/<int:bid>",methods=["POST"])
@login_required
def review(bid):
    rating=int(request.form.get("rating",0)); comment=request.form.get("comment","")
    if rating not in range(1,6): flash("Select 1 to 5 stars.","error"); return redirect(url_for("bookings"))
    c=connect(); b=c.execute("SELECT * FROM bookings WHERE id=? AND customer_id=? AND status='completed'",(bid,session["uid"])).fetchone()
    if not b: c.close(); flash("You can review after completion.","error"); return redirect(url_for("bookings"))
    try: c.execute("INSERT INTO reviews(customer_id,fundi_id,booking_id,rating,comment) VALUES(?,?,?,?,?)",(session["uid"],b["fundi_id"],bid,rating,comment)); c.commit(); flash("Review saved.","success")
    except sqlite3.IntegrityError: flash("Already reviewed.","error")
    c.close(); return redirect(url_for("bookings"))
@app.route("/admin")
@login_required
@admin_required
def admin():
    c=connect(); pending=c.execute("SELECT f.*,u.name,u.email FROM fundis f JOIN users u ON u.id=f.user_id WHERE f.verified=0").fetchall()
    fs=c.execute("SELECT f.*,u.name FROM fundis f JOIN users u ON u.id=f.user_id ORDER BY f.id DESC").fetchall()
    bs=c.execute("SELECT b.*,f.business,u.name customer FROM bookings b JOIN fundis f ON f.id=b.fundi_id JOIN users u ON u.id=b.customer_id ORDER BY b.id DESC").fetchall()
    ads=c.execute("SELECT * FROM ads ORDER BY id DESC").fetchall(); c.close()
    return render_template("admin.html",pending=pending,fs=fs,bs=bs,ads=ads)
@app.route("/admin/fundi/<int:fid>/<action>",methods=["POST"])
@login_required
@admin_required
def manage_fundi(fid,action):
    allowed={"verify":"verified=1,active=1","reject":"verified=0,active=0","deactivate":"active=0","activate":"active=1","feature":"featured=1","unfeature":"featured=0"}
    if action not in allowed: abort(400)
    c=connect(); c.execute("UPDATE fundis SET "+allowed[action]+" WHERE id=?",(fid,)); c.commit(); c.close(); flash("Listing updated.","success"); return redirect(url_for("admin"))
@app.route("/admin/booking/<int:bid>/<status>",methods=["POST"])
@login_required
@admin_required
def manage_booking(bid,status):
    if status not in ["pending","accepted","completed","cancelled"]: abort(400)
    c=connect(); c.execute("UPDATE bookings SET status=? WHERE id=?",(status,bid)); c.commit(); c.close(); return redirect(url_for("admin"))
@app.route("/admin/ad",methods=["POST"])
@login_required
@admin_required
def create_ad():
    vals=[request.form.get(k,"").strip() for k in ["business","phone","county","message"]]
    if vals[0] and vals[1] and vals[3]:
        c=connect(); c.execute("INSERT INTO ads(business,phone,county,message) VALUES(?,?,?,?)",vals); c.commit(); c.close(); flash("Advert added.","success")
    return redirect(url_for("admin"))
@app.route("/admin/ad/<int:aid>/toggle",methods=["POST"])
@login_required
@admin_required
def toggle_ad(aid):
    c=connect(); c.execute("UPDATE ads SET active=1-active WHERE id=?",(aid,)); c.commit(); c.close(); return redirect(url_for("admin"))
@app.route("/about")
def about(): return render_template("about.html")
@app.route("/help")
def help(): return render_template("help.html")
if __name__=="__main__": app.run(host="127.0.0.1",port=5000,debug=False)
