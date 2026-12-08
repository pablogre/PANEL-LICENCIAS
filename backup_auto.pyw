# -*- coding: utf-8 -*-
"""BACKUP AUTOMATICO (silencioso) - lo corre la tarea programada. Respeta el metodo del config."""
import os, sys, json, gzip, shutil, glob, smtplib, datetime, subprocess
from email.mime.text import MIMEText
import pymysql
APP_DIR=os.path.dirname(os.path.abspath(__file__))
CFG=os.path.join(APP_DIR,"config_gestor.json"); LOG=os.path.join(APP_DIR,"backup_auto.log")
def log(m):
    l=f"[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] {m}"
    try: open(LOG,"a",encoding="utf-8").write(l+"\n")
    except Exception: pass
def cargar(): 
    with open(CFG,encoding="utf-8") as f: return json.load(f)
def detectar_mysqldump():
    c=[]
    for base in [r"C:\Program Files",r"C:\Program Files (x86)"]:
        for p in ["MariaDB*","MySQL*","MySQL\\MySQL Server*"]:
            c+=glob.glob(os.path.join(base,p,"bin","mysqldump.exe"))
    for x in c:
        if os.path.exists(x): return x
    return ""
def _esc(cur,v):
    if v is None: return "NULL"
    if isinstance(v,bool): return "1" if v else "0"
    if isinstance(v,(int,float)): return str(v)
    if isinstance(v,(bytes,bytearray)): return "0x"+v.hex() if v else "''"
    if isinstance(v,(datetime.datetime,datetime.date,datetime.time)): return "'"+str(v)+"'"
    return "'"+cur.connection.escape_string(str(v))+"'"
def bk_python(cfg,rsql):
    con=pymysql.connect(host=cfg["host"],port=int(cfg["port"]),user=cfg["user"],password=cfg["password"],database=cfg["db"],charset="utf8mb4",autocommit=True)
    cur=con.cursor(); cur.execute("SHOW TABLES"); tablas=[r[0] for r in cur.fetchall()]
    with open(rsql,"w",encoding="utf-8",newline="\n") as f:
        f.write(f"SET NAMES utf8mb4;\nSET FOREIGN_KEY_CHECKS=0;\n\n")
        for t in tablas:
            cur.execute(f"SHOW CREATE TABLE `{t}`"); f.write(f"\nDROP TABLE IF EXISTS `{t}`;\n{cur.fetchone()[1]};\n\n")
            cur.execute(f"SELECT * FROM `{t}`"); cols=[d[0] for d in cur.description]; cl=", ".join(f"`{c}`" for c in cols)
            while True:
                fs=cur.fetchmany(500)
                if not fs: break
                f.write(f"INSERT INTO `{t}` ({cl}) VALUES\n"+",\n".join(f"({', '.join(_esc(cur,v) for v in fila)})" for fila in fs)+";\n")
        f.write("\nSET FOREIGN_KEY_CHECKS=1;\n")
    cur.close(); con.close()
def bk_dump(cfg,rsql):
    exe=cfg.get("mysqldump") or detectar_mysqldump()
    if not exe or not os.path.exists(exe): raise RuntimeError("mysqldump.exe no encontrado")
    cmd=[exe,"-h",cfg["host"],"-P",str(cfg["port"]),"-u",cfg["user"],f"-p{cfg['password']}",
         "--single-transaction","--routines","--triggers","--events","--default-character-set=utf8mb4",cfg["db"]]
    with open(rsql,"w",encoding="utf-8") as out:
        r=subprocess.run(cmd,stdout=out,stderr=subprocess.PIPE,text=True)
    if r.returncode!=0: raise RuntimeError("mysqldump: "+(r.stderr or "")[:200])
def backup(cfg):
    stamp=datetime.datetime.now().strftime("%Y-%m-%d_%H%M"); ngz=f"{cfg['db']}_{stamp}.sql.gz"; nsql=f"{cfg['db']}_{stamp}.sql"
    tmp=cfg.get("tmp") or os.path.join(APP_DIR,"_tmp"); os.makedirs(tmp,exist_ok=True); os.makedirs(cfg["dest"],exist_ok=True)
    rsql=os.path.join(tmp,nsql); rgz=os.path.join(tmp,ngz); dest=os.path.join(cfg["dest"],ngz)
    (bk_python if cfg.get("metodo")=="python" else bk_dump)(cfg,rsql)
    with open(rsql,"rb") as a, gzip.open(rgz,"wb") as b: shutil.copyfileobj(a,b)
    os.remove(rsql); mb=os.path.getsize(rgz)/(1024*1024); shutil.copy2(rgz,dest); os.remove(rgz)
    lim=datetime.datetime.now()-datetime.timedelta(days=int(cfg.get("dias",7)))
    for n in os.listdir(cfg["dest"]):
        if n.startswith(f"{cfg['db']}_") and (n.endswith(".gz") or n.endswith(".sql")):
            r=os.path.join(cfg["dest"],n)
            try:
                if datetime.datetime.fromtimestamp(os.path.getmtime(r))<lim: os.remove(r)
            except OSError: pass
    return dest,mb
def mail(cfg,a,c):
    if not (cfg.get("mail_from") and cfg.get("mail_pass") and cfg.get("mail_to")): return
    try:
        m=MIMEText(c,"plain","utf-8"); m["Subject"]=a; m["From"]=cfg["mail_from"]; m["To"]=cfg["mail_to"]
        s=smtplib.SMTP("smtp.gmail.com",587,timeout=30); s.starttls(); s.login(cfg["mail_from"],cfg["mail_pass"])
        s.sendmail(cfg["mail_from"],[x.strip() for x in cfg["mail_to"].split(",")],m.as_string()); s.quit(); log("Mail enviado.")
    except Exception as e: log(f"Mail NO enviado: {e}")
def main():
    if not os.path.exists(CFG): log("Falta config_gestor.json"); return
    cfg=cargar(); log("=== Backup automatico iniciado ===")
    try:
        d,mb=backup(cfg); log(f"OK: {os.path.basename(d)} ({mb:.1f} MB, metodo {cfg.get('metodo')})")
        mail(cfg,f"[OK] Backup {cfg['db']} - {datetime.datetime.now():%d/%m/%Y %H:%M}",
             f"Backup EXITOSO\nBase: {cfg['db']}\nArchivo: {os.path.basename(d)}\nTamano: {mb:.1f} MB\nMetodo: {cfg.get('metodo')}\nDestino: {cfg['dest']}\nFecha: {datetime.datetime.now():%d/%m/%Y %H:%M:%S}")
    except Exception as e:
        log(f"ERROR: {e}")
        mail(cfg,f"[ERROR] Backup {cfg.get('db')} - {datetime.datetime.now():%d/%m/%Y %H:%M}",f"Backup FALLIDO\nError: {e}\nFecha: {datetime.datetime.now():%d/%m/%Y %H:%M:%S}")
    log("=== Fin ===")
if __name__=="__main__": main()
