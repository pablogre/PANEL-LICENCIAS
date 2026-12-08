# -*- coding: utf-8 -*-
"""
====================================================================
 GESTOR DE BACKUP - SOLVENTIUM ERP  (app visual + auto + email)
 Metodo de backup elegible: mysqldump (oficial) o Python (pymysql)
====================================================================
"""
import os, sys, json, gzip, shutil, string, ctypes, smtplib, glob, zipfile
import datetime, threading, subprocess
from email.mime.text import MIMEText
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
try:
    import pymysql
except ImportError:
    pymysql = None

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(APP_DIR, "config_gestor.json")

AZUL="#2473C8"; AZUL_OSC="#0A2140"; VERDE="#2e9e5b"; ROJO="#dc3545"; GRIS="#64748b"; BG="#f1f5f9"


# ============ CONFIG ============
def config_default():
    return {"host":"localhost","port":3306,"user":"pos_user","password":"","db":"contable",
            "dest":"","dias":7,"tmp":os.path.join(APP_DIR,"_tmp"),
            "metodo":"mysqldump","mysqldump":"","mail_from":"","mail_pass":"","mail_to":"","hora":"03:00","origen_docs":""}

def cargar_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, encoding="utf-8") as f:
                return {**config_default(), **json.load(f)}
        except Exception:
            pass
    return config_default()

def guardar_config(cfg):
    with open(CONFIG_FILE,"w",encoding="utf-8") as f:
        json.dump(cfg,f,indent=2,ensure_ascii=False)


# ============ DETECTAR MYSQLDUMP ============
def detectar_mysqldump():
    candidatos = []
    for base in [r"C:\Program Files", r"C:\Program Files (x86)"]:
        for patron in ["MariaDB*", "MySQL*", "MySQL\\MySQL Server*"]:
            candidatos += glob.glob(os.path.join(base, patron, "bin", "mysqldump.exe"))
    # xampp / wamp comunes
    candidatos += glob.glob(r"C:\xampp\mysql\bin\mysqldump.exe")
    candidatos += glob.glob(r"C:\wamp*\bin\mysql\mysql*\bin\mysqldump.exe")
    for c in candidatos:
        if os.path.exists(c):
            return c
    return ""


# ============ BACKUP: PYTHON ============
def _esc(cur,v):
    if v is None: return "NULL"
    if isinstance(v,bool): return "1" if v else "0"
    if isinstance(v,(int,float)): return str(v)
    if isinstance(v,(bytes,bytearray)): return "0x"+v.hex() if v else "''"
    if isinstance(v,(datetime.datetime,datetime.date,datetime.time)): return "'"+str(v)+"'"
    return "'"+cur.connection.escape_string(str(v))+"'"

def backup_python(cfg, ruta_sql, log):
    con = pymysql.connect(host=cfg["host"],port=int(cfg["port"]),user=cfg["user"],
                          password=cfg["password"],database=cfg["db"],charset="utf8mb4",autocommit=True)
    cur=con.cursor(); cur.execute("SHOW TABLES")
    tablas=[r[0] for r in cur.fetchall()]
    log(f"{len(tablas)} tablas (metodo Python)...")
    with open(ruta_sql,"w",encoding="utf-8",newline="\n") as f:
        f.write(f"-- Backup {cfg['db']} {datetime.datetime.now():%Y-%m-%d %H:%M:%S}\nSET NAMES utf8mb4;\nSET FOREIGN_KEY_CHECKS=0;\n\n")
        for t in tablas:
            cur.execute(f"SHOW CREATE TABLE `{t}`")
            f.write(f"\nDROP TABLE IF EXISTS `{t}`;\n{cur.fetchone()[1]};\n\n")
            cur.execute(f"SELECT * FROM `{t}`")
            cols=[d[0] for d in cur.description]; cl=", ".join(f"`{c}`" for c in cols)
            while True:
                filas=cur.fetchmany(500)
                if not filas: break
                vals=[f"({', '.join(_esc(cur,v) for v in fila)})" for fila in filas]
                f.write(f"INSERT INTO `{t}` ({cl}) VALUES\n"+",\n".join(vals)+";\n")
        f.write("\nSET FOREIGN_KEY_CHECKS=1;\n")
    n=len(tablas); cur.close(); con.close()
    return n

# ============ BACKUP: MYSQLDUMP ============
def backup_mysqldump(cfg, ruta_sql, log):
    exe = cfg.get("mysqldump") or detectar_mysqldump()
    if not exe or not os.path.exists(exe):
        raise RuntimeError("No se encontro mysqldump.exe. Configura la ruta o usa metodo Python.")
    log("Ejecutando mysqldump (metodo oficial)...")
    cmd=[exe,"-h",cfg["host"],"-P",str(cfg["port"]),"-u",cfg["user"],f"-p{cfg['password']}",
         "--single-transaction","--routines","--triggers","--events",
         "--default-character-set=utf8mb4",cfg["db"]]
    with open(ruta_sql,"w",encoding="utf-8") as out:
        r=subprocess.run(cmd,stdout=out,stderr=subprocess.PIPE,text=True)
    if r.returncode!=0:
        raise RuntimeError("mysqldump fallo: "+(r.stderr or "error").strip()[:300])
    return None

# ============ DOCUMENTOS ============
def comprimir_documentos(cfg, log):
    base = cfg.get("origen_docs") or APP_DIR
    carpetas = [os.path.join(base, "static", "comprobantes"),
                os.path.join(base, "static", "flota_docs")]
    existentes = [c for c in carpetas if os.path.isdir(c)]
    if not existentes:
        log("Documentos: sin carpetas static/comprobantes ni static/flota_docs. Se omite.")
        return None
    tmp = cfg.get("tmp") or os.path.join(APP_DIR, "_tmp")
    os.makedirs(tmp, exist_ok=True); os.makedirs(cfg["dest"], exist_ok=True)
    nzip = f"documentos_{cfg['db']}.zip"
    rzip = os.path.join(tmp, nzip); destino = os.path.join(cfg["dest"], nzip)
    log(f"Documentos: comprimiendo {len(existentes)} carpeta(s)...")
    n = 0
    with zipfile.ZipFile(rzip, "w", zipfile.ZIP_DEFLATED) as z:
        for carpeta in existentes:
            for dp, _dn, fns in os.walk(carpeta):
                for fn in fns:
                    ruta = os.path.join(dp, fn)
                    arc = os.path.relpath(ruta, base).replace("\\", "/")
                    try:
                        z.write(ruta, arc); n += 1
                    except OSError:
                        pass
    mb = os.path.getsize(rzip) / (1024 * 1024)
    shutil.copy2(rzip, destino); os.remove(rzip)
    log(f"Documentos: {n} archivos -> {os.path.basename(destino)} ({mb:.1f} MB)")
    return destino, mb, n

# ============ ORQUESTADOR ============
def hacer_backup(cfg, log):
    if pymysql is None and cfg.get("metodo")=="python":
        raise RuntimeError("Falta pymysql")
    stamp=datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
    nsql=f"{cfg['db']}_{stamp}.sql"; ngz=nsql+".gz"
    tmp=cfg.get("tmp") or os.path.join(APP_DIR,"_tmp")
    os.makedirs(tmp,exist_ok=True); os.makedirs(cfg["dest"],exist_ok=True)
    rsql=os.path.join(tmp,nsql); rgz=os.path.join(tmp,ngz); destino=os.path.join(cfg["dest"],ngz)

    log(f"Metodo: {cfg.get('metodo','mysqldump')}. Generando dump...")
    if cfg.get("metodo")=="python":
        backup_python(cfg,rsql,log)
    else:
        backup_mysqldump(cfg,rsql,log)

    log("Comprimiendo...")
    with open(rsql,"rb") as a, gzip.open(rgz,"wb") as b: shutil.copyfileobj(a,b)
    os.remove(rsql)
    mb=os.path.getsize(rgz)/(1024*1024)
    log("Copiando al destino...")
    shutil.copy2(rgz,destino); os.remove(rgz)

    lim=datetime.datetime.now()-datetime.timedelta(days=int(cfg.get("dias",7)))
    borrados=0
    for n in os.listdir(cfg["dest"]):
        if n.startswith(f"{cfg['db']}_") and (n.endswith(".gz") or n.endswith(".sql")):
            r=os.path.join(cfg["dest"],n)
            try:
                if datetime.datetime.fromtimestamp(os.path.getmtime(r))<lim: os.remove(r); borrados+=1
            except OSError: pass
    if borrados: log(f"Borrados {borrados} viejos.")
    try:
        comprimir_documentos(cfg, log)
    except Exception as e:
        log(f"Documentos: error al comprimir (se continua): {e}")
    log(f"LISTO: {os.path.basename(destino)} ({mb:.1f} MB)")
    return destino, mb


# ============ RESTORE ============
def _partir(sql):
    out,buf=[],[]
    for ln in sql.splitlines():
        s=ln.strip()
        if (s.startswith("--") or s=="") and not buf: continue
        buf.append(ln); txt="\n".join(buf)
        if txt.rstrip().endswith(";") and (txt.count("'")-txt.count("\\'"))%2==0:
            out.append(txt.rstrip().rstrip(";")); buf=[]
    if buf:
        r="\n".join(buf).strip().rstrip(";")
        if r: out.append(r)
    return [x for x in out if x.strip()]

def restaurar(cfg,archivo,db_destino,log):
    if pymysql is None: raise RuntimeError("Falta pymysql")
    log(f"Leyendo {os.path.basename(archivo)}...")
    if archivo.lower().endswith(".gz"):
        with gzip.open(archivo,"rt",encoding="utf-8") as f: sql=f.read()
    else:
        with open(archivo,"r",encoding="utf-8") as f: sql=f.read()
    sent=_partir(sql); log(f"{len(sent)} sentencias en '{db_destino}'...")
    con=pymysql.connect(host=cfg["host"],port=int(cfg["port"]),user=cfg["user"],
                        password=cfg["password"],database=db_destino,charset="utf8mb4",autocommit=False)
    cur=con.cursor(); idx=0
    try:
        cur.execute("SET FOREIGN_KEY_CHECKS=0")
        for idx,s in enumerate(sent,1):
            cur.execute(s)
            if idx%100==0: log(f"  {idx}/{len(sent)}...")
        cur.execute("SET FOREIGN_KEY_CHECKS=1"); con.commit()
    except Exception as e:
        con.rollback(); raise RuntimeError(f"Error en sentencia {idx}: {e}\nROLLBACK hecho.")
    finally:
        cur.close(); con.close()
    log(f"LISTO: base '{db_destino}' restaurada.")


# ============ EMAIL ============
def enviar_mail(cfg,asunto,cuerpo):
    if not (cfg.get("mail_from") and cfg.get("mail_pass") and cfg.get("mail_to")):
        return False,"email no configurado"
    try:
        m=MIMEText(cuerpo,"plain","utf-8"); m["Subject"]=asunto; m["From"]=cfg["mail_from"]; m["To"]=cfg["mail_to"]
        s=smtplib.SMTP("smtp.gmail.com",587,timeout=30); s.starttls()
        s.login(cfg["mail_from"],cfg["mail_pass"])
        s.sendmail(cfg["mail_from"],[x.strip() for x in cfg["mail_to"].split(",")],m.as_string()); s.quit()
        return True,"ok"
    except Exception as e:
        return False,str(e)


# ============ UNIDADES / TAREA ============
def unidades():
    res=[]
    try:
        bm=ctypes.windll.kernel32.GetLogicalDrives()
        for i,L in enumerate(string.ascii_uppercase):
            if bm&(1<<i):
                t=ctypes.windll.kernel32.GetDriveTypeW(f"{L}:\\")
                res.append(f"{L}: ({ {2:'USB',3:'fijo',4:'red',5:'CD'}.get(t,'otro') })")
    except Exception: pass
    return res

def _pythonw():
    p=os.path.join(sys.prefix,"pythonw.exe")
    return p if os.path.exists(p) else "pythonw"

def crear_tarea(cfg):
    tr=f'"{_pythonw()}" "{os.path.join(APP_DIR,"backup_auto.pyw")}"'
    cmd=["schtasks","/Create","/TN","BackupSOLVENTIUM","/TR",tr,"/SC","DAILY",
         "/ST",cfg.get("hora","03:00"),"/RL","HIGHEST","/F"]
    r=subprocess.run(cmd,capture_output=True,text=True,shell=True)
    if r.returncode!=0: raise RuntimeError((r.stderr or r.stdout or "error").strip())

def borrar_tarea():
    subprocess.run(["schtasks","/Delete","/TN","BackupSOLVENTIUM","/F"],
                   capture_output=True,text=True,shell=True)


# ============ APP ============
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg={**config_default(),**cargar_config()}
        self.title("Gestor de Backup - SOLVENTIUM ERP"); self.geometry("670x620")
        self.configure(bg=BG); self.resizable(False,False)
        head=tk.Frame(self,bg="white",height=80); head.pack(fill="x"); head.pack_propagate(False)
        # Logo SOLVENTIUM completo a la IZQUIERDA
        try:
            _lp = os.path.join(APP_DIR, "logo_header.png")
            self._logo_img = tk.PhotoImage(file=_lp)
            tk.Label(head, image=self._logo_img, bg="white").pack(side="left", padx=(16,10), pady=12)
        except Exception:
            tk.Label(head, text="SOLVENTIUM ERP", bg="white", fg=AZUL_OSC,
                     font=("Segoe UI",18,"bold")).pack(side="left", padx=(16,10))
        # Titulo del modulo a la DERECHA
        tk.Label(head, text="Gestor de Backup  ", bg="white", fg=AZUL_OSC,
                 font=("Segoe UI",17,"bold")).pack(side="right", padx=10)
        # linea azul debajo del header
        tk.Frame(self, bg=AZUL, height=3).pack(fill="x")
        self.lbl=tk.Label(self,text="",bg=BG,fg=GRIS,font=("Segoe UI",9),justify="left"); self.lbl.pack(fill="x",padx=20,pady=(10,2))
        cont=tk.Frame(self,bg=BG); cont.pack(fill="x",padx=20,pady=4)
        self._b(cont,"HACER BACKUP AHORA",VERDE,self.on_backup)
        self._b(cont,"RESTAURAR BACKUP",ROJO,self.on_rest)
        fila=tk.Frame(cont,bg=BG); fila.pack(fill="x",pady=5)
        tk.Button(fila,text="CONFIGURAR",bg=AZUL,fg="white",font=("Segoe UI",12,"bold"),
                  relief="flat",cursor="hand2",height=2,command=self.on_cfg).pack(side="left",fill="x",expand=True,padx=(0,4))
        tk.Button(fila,text="PROGRAMACION + EMAIL",bg=GRIS,fg="white",font=("Segoe UI",12,"bold"),
                  relief="flat",cursor="hand2",height=2,command=self.on_prog).pack(side="left",fill="x",expand=True,padx=(4,0))
        tk.Button(cont,text="AYUDA / SQL UTILES",bg=AZUL_OSC,fg="white",font=("Segoe UI",11,"bold"),
                  relief="flat",cursor="hand2",height=2,command=self.on_ayuda).pack(fill="x",pady=(2,0))
        tk.Label(self,text="Actividad:",bg=BG,fg=GRIS,font=("Segoe UI",9,"bold")).pack(anchor="w",padx=20,pady=(8,2))
        self.txt=tk.Text(self,height=9,bg="#0b1220",fg="#d1e7ff",font=("Consolas",9),relief="flat")
        self.txt.pack(fill="both",expand=True,padx=20,pady=(0,16))
        self.refrescar()
        if not self.cfg.get("dest") or not self.cfg.get("password"):
            self.log("Primero apreta CONFIGURAR.")

    def _b(self,p,t,c,cmd):
        tk.Button(p,text=t,bg=c,fg="white",font=("Segoe UI",13,"bold"),relief="flat",
                  cursor="hand2",height=2,command=cmd).pack(fill="x",pady=5)
    def log(self,m):
        self.txt.insert("end",f"[{datetime.datetime.now():%H:%M:%S}] {m}\n"); self.txt.see("end"); self.update_idletasks()
    def refrescar(self):
        c=self.cfg; mail="OK" if c.get("mail_from") and c.get("mail_pass") else "(sin configurar)"
        met = "mysqldump (oficial)" if c.get("metodo")=="mysqldump" else "Python (pymysql)"
        self.lbl.config(text=f"Base: {c.get('db')}  |  Usuario: {c.get('user')}  |  Metodo: {met}\n"
                             f"Destino: {c.get('dest') or '(sin configurar)'}  |  Retencion: {c.get('dias')} dias\n"
                             f"Email: {mail}  |  Backup diario {c.get('hora','03:00')}")
    def on_backup(self):
        if not self.cfg.get("dest") or not self.cfg.get("password"):
            messagebox.showwarning("Falta configurar","Configura la base y el destino."); return
        self._run(self._bk,"Backup")
    def _bk(self):
        try:
            dest,mb=hacer_backup(self.cfg,self.log)
            self._mail(f"[OK] Backup {self.cfg['db']} - {datetime.datetime.now():%d/%m/%Y %H:%M}",
                       f"Backup EXITOSO\nBase: {self.cfg['db']}\nArchivo: {os.path.basename(dest)}\n"
                       f"Tamano: {mb:.1f} MB\nMetodo: {self.cfg.get('metodo')}\nDestino: {self.cfg['dest']}")
        except Exception as e:
            self.log(f"ERROR: {e}")
            self._mail(f"[ERROR] Backup {self.cfg.get('db')} - {datetime.datetime.now():%d/%m/%Y %H:%M}",
                       f"Backup FALLIDO\nError: {e}")
            raise
    def _mail(self,a,c):
        ok,d=enviar_mail(self.cfg,a,c); self.log("Mail enviado." if ok else f"(Mail no enviado: {d})")
    def on_rest(self):
        if not self.cfg.get("password"):
            messagebox.showwarning("Falta configurar","Configura la base."); return
        ini=self.cfg.get("dest") if os.path.isdir(self.cfg.get("dest","")) else "C:\\"
        arch=filedialog.askopenfilename(title="Elegi el backup",initialdir=ini,
                                        filetypes=[("Backups","*.gz *.sql"),("Todos","*.*")])
        if not arch: return
        db=simple_input(self,"Restaurar en la base:",self.cfg.get("db"))
        if not db: return
        if not messagebox.askyesno("CONFIRMAR",f"RESTAURAR:\n{os.path.basename(arch)}\nen '{db}'.\n\nEsto PISA los datos actuales. Continuar?"):
            return
        self._run(lambda: restaurar(self.cfg,arch,db,self.log),"Restauracion")
    def on_cfg(self): VentanaConfig(self)
    def on_prog(self): VentanaProg(self)
    def _run(self,fn,nom):
        def w():
            try:
                self.log(f"=== {nom} iniciado ==="); fn(); self.log(f"=== {nom} OK ===")
                messagebox.showinfo(nom,f"{nom} completado.")
            except Exception as e:
                self.log(f"ERROR: {e}"); messagebox.showerror(nom,f"Fallo:\n{e}")
        threading.Thread(target=w,daemon=True).start()


    def on_ayuda(self): VentanaAyuda(self)


class VentanaAyuda(tk.Toplevel):
    """Comandos SQL utiles, listos para copiar."""
    SECCIONES = [
        ("Crear base de PRUEBA para restaurar (usar root/admin de MariaDB)",
         "Para probar una restauracion sin tocar la base real. Crea la base y le da\n"
         "permiso al usuario pos_user. Cambia 'contable_bak' por el nombre que quieras.",
         "CREATE DATABASE contable_bak CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;\n"
         "GRANT ALL PRIVILEGES ON contable_bak.* TO 'pos_user'@'localhost';\n"
         "FLUSH PRIVILEGES;"),
        ("Dar permiso a pos_user sobre una base existente (root/admin)",
         "Si una base ya existe pero pos_user no puede tocarla (error Access denied).",
         "GRANT ALL PRIVILEGES ON nombre_base.* TO 'pos_user'@'localhost';\n"
         "FLUSH PRIVILEGES;"),
        ("Borrar la base de prueba cuando ya no la necesites (root/admin)",
         "Elimina la base de prueba que creaste para testear la restauracion.",
         "DROP DATABASE contable_bak;"),
        ("Ver el tamano de las bases (root/admin)",
         "Lista las bases y cuanto ocupan en MB.",
         "SELECT table_schema AS base,\n"
         "       ROUND(SUM(data_length+index_length)/1024/1024,1) AS MB\n"
         "FROM information_schema.tables\n"
         "GROUP BY table_schema ORDER BY MB DESC;"),
        ("IMPORTANTE: la carpeta del recolector debe ser la MISMA del destino",
         "El destino que configuras en este gestor (donde se guardan los .gz) y la\n"
         "carpeta que pones en app_c.py (registrar_backups_web) TIENEN QUE SER LA MISMA.\n"
         "Si no coinciden, el recolector no encuentra los backups.\n"
         "Recomendado: usar una carpeta LOCAL del server (no Google Drive), ej:\n"
         "   Destino del gestor:      C:\\CORRALON\\backups\\_local\n"
         "   carpeta en app_c.py:     C:\\CORRALON\\backups\\_local\n"
         "Asi el backup queda local (siempre disponible) y el recolector lo baja.",
         "C:\\CORRALON\\backups\\_local"),
        ("RECOLECTOR: activar la descarga de backups en el server (app_c.py)",
         "Pega estas lineas al FINAL de app_c.py, justo ANTES de\n"
         "'if __name__ == ...'. Cambia la carpeta y la clave por las de este cliente.\n"
         "Necesita el archivo backups_web.py en la misma carpeta que app_c.py.",
         "from backups_web import registrar_backups_web\n"
         "registrar_backups_web(\n"
         "    app,\n"
         "    carpeta=r\"C:\\CORRALON\\backups\\_local\",\n"
         "    clave=\"PONER-UNA-CLAVE-LARGA-Y-UNICA\"\n"
         ")"),
        ("RECOLECTOR: probar que el server expone los backups",
         "Abri esta URL en el navegador (cambia el dominio y la clave).\n"
         "Si responde {\"ok\": true} esta funcionando.",
         "http://TU-CLIENTE.dyndns.info/_backups/ping?clave=TU-CLAVE"),
        ("Resetear la password de root de MariaDB (avanzado, con cuidado)",
         "Solo si perdiste la clave de root. Se corre desde la consola de Windows,\n"
         "NO en el editor SQL. Requiere parar y arrancar el servicio.",
         "net stop MariaDB\n"
         "mysqld --skip-grant-tables --skip-networking\n"
         "-- en otra consola:\n"
         "mysql -u root\n"
         "FLUSH PRIVILEGES;\n"
         "ALTER USER 'root'@'localhost' IDENTIFIED BY 'NuevaClave';\n"
         "-- luego cerrar y:  net start MariaDB"),
    ]

    def __init__(self, app):
        super().__init__(app); self.app=app
        self.title("Ayuda / SQL utiles"); self.geometry("640x620"); self.configure(bg=BG)
        self.transient(app); self.grab_set()
        tk.Label(self,text="Comandos SQL utiles",bg=BG,fg=AZUL_OSC,
                 font=("Segoe UI",15,"bold")).pack(pady=(14,2))
        tk.Label(self,text="Copia el que necesites y pegalo en HeidiSQL / phpMyAdmin / consola.",
                 bg=BG,fg=GRIS,font=("Segoe UI",9)).pack(pady=(0,8))
        # area scrollable
        cont=tk.Frame(self,bg=BG); cont.pack(fill="both",expand=True,padx=16,pady=4)
        canvas=tk.Canvas(cont,bg=BG,highlightthickness=0)
        sb=tk.Scrollbar(cont,orient="vertical",command=canvas.yview)
        inner=tk.Frame(canvas,bg=BG)
        inner.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0,0),window=inner,anchor="nw",width=590)
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left",fill="both",expand=True); sb.pack(side="right",fill="y")
        canvas.bind_all("<MouseWheel>",lambda e:canvas.yview_scroll(int(-e.delta/120),"units"))
        for titulo,desc,sql in self.SECCIONES:
            self._bloque(inner,titulo,desc,sql)

    def _bloque(self, parent, titulo, desc, sql):
        f=tk.Frame(parent,bg="white",highlightbackground="#cbd5e1",highlightthickness=1)
        f.pack(fill="x",pady=6,padx=2)
        tk.Label(f,text=titulo,bg="white",fg=AZUL,font=("Segoe UI",10,"bold"),
                 wraplength=560,justify="left").pack(anchor="w",padx=10,pady=(8,2))
        tk.Label(f,text=desc,bg="white",fg=GRIS,font=("Segoe UI",8),
                 wraplength=560,justify="left").pack(anchor="w",padx=10)
        box=tk.Text(f,height=sql.count(chr(10))+1,bg="#0b1220",fg="#d1e7ff",
                    font=("Consolas",9),relief="flat",wrap="none")
        box.insert("1.0",sql); box.configure(state="disabled")
        box.pack(fill="x",padx=10,pady=(4,6))
        def copiar(s=sql):
            self.clipboard_clear(); self.clipboard_append(s); self.update()
            messagebox.showinfo("Copiado","Comando copiado al portapapeles.")
        tk.Button(f,text="Copiar",bg=VERDE,fg="white",relief="flat",font=("Segoe UI",9,"bold"),
                  cursor="hand2",command=copiar).pack(anchor="e",padx=10,pady=(0,8))


def simple_input(parent,texto,default=""):
    dlg=tk.Toplevel(parent); dlg.title("Base"); dlg.configure(bg=BG); dlg.geometry("380x140")
    dlg.transient(parent); dlg.grab_set()
    tk.Label(dlg,text=texto,bg=BG,font=("Segoe UI",10)).pack(pady=(18,6))
    var=tk.StringVar(value=default); e=tk.Entry(dlg,textvariable=var,font=("Segoe UI",11),width=30); e.pack(); e.focus()
    res={"v":None}
    def ok(): res["v"]=var.get().strip(); dlg.destroy()
    tk.Button(dlg,text="Aceptar",bg=AZUL,fg="white",font=("Segoe UI",10,"bold"),relief="flat",command=ok,width=12).pack(pady=14)
    dlg.wait_window(); return res["v"]


class VentanaConfig(tk.Toplevel):
    def __init__(self,app):
        super().__init__(app); self.app=app; self.cfg=dict(app.cfg)
        self.title("Configurar"); self.geometry("560x700"); self.configure(bg=BG)
        self.transient(app); self.grab_set()
        tk.Label(self,text="Configuracion",bg=BG,fg=AZUL_OSC,font=("Segoe UI",15,"bold")).pack(pady=(14,8))
        form=tk.Frame(self,bg=BG); form.pack(padx=24,fill="x")
        self.v={}
        for i,(k,l) in enumerate([("db","Base:"),("user","Usuario:"),("password","Password:"),
                                  ("host","Host:"),("port","Puerto:"),("dias","Dias a conservar:")]):
            tk.Label(form,text=l,bg=BG,font=("Segoe UI",10)).grid(row=i,column=0,sticky="w",pady=4)
            var=tk.StringVar(value=str(self.cfg.get(k,"")))
            tk.Entry(form,textvariable=var,font=("Segoe UI",10),width=34,
                     show="*" if k=="password" else "").grid(row=i,column=1,pady=4,padx=8)
            self.v[k]=var
        # Metodo
        tk.Label(self,text="Metodo de backup:",bg=BG,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=24,pady=(10,2))
        self.v_met=tk.StringVar(value=self.cfg.get("metodo","mysqldump"))
        fm=tk.Frame(self,bg=BG); fm.pack(anchor="w",padx=24)
        tk.Radiobutton(fm,text="mysqldump (oficial, recomendado)",variable=self.v_met,value="mysqldump",
                       bg=BG,font=("Segoe UI",10),command=self._toggle_dump).pack(anchor="w")
        tk.Radiobutton(fm,text="Python (pymysql, sin depender de mysqldump)",variable=self.v_met,value="python",
                       bg=BG,font=("Segoe UI",10),command=self._toggle_dump).pack(anchor="w")
        # Ruta mysqldump
        self.fr_dump=tk.Frame(self,bg=BG); self.fr_dump.pack(fill="x",padx=24,pady=(4,0))
        tk.Label(self.fr_dump,text="Ruta mysqldump.exe:",bg=BG,font=("Segoe UI",9)).pack(anchor="w")
        rf=tk.Frame(self.fr_dump,bg=BG); rf.pack(fill="x")
        self.v_dump=tk.StringVar(value=self.cfg.get("mysqldump",""))
        tk.Entry(rf,textvariable=self.v_dump,font=("Segoe UI",9)).pack(side="left",fill="x",expand=True)
        tk.Button(rf,text="Detectar",bg=GRIS,fg="white",relief="flat",font=("Segoe UI",8,"bold"),
                  cursor="hand2",command=self._detectar).pack(side="left",padx=4)
        # Destino
        tk.Label(self,text="Destino:",bg=BG,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=24,pady=(10,2))
        u=unidades()
        if u: tk.Label(self,text="Unidades: "+"  ".join(u),bg=BG,fg=GRIS,font=("Segoe UI",8)).pack(anchor="w",padx=24)
        fr=tk.Frame(self,bg=BG); fr.pack(fill="x",padx=24,pady=3)
        self.v_dest=tk.StringVar(value=self.cfg.get("dest",""))
        tk.Entry(fr,textvariable=self.v_dest,font=("Segoe UI",9)).pack(side="left",fill="x",expand=True)
        tk.Button(fr,text="Elegir...",bg=AZUL,fg="white",relief="flat",font=("Segoe UI",9,"bold"),
                  cursor="hand2",command=self._eleg).pack(side="left",padx=4)
        # Origen documentos (carpeta que contiene /static)
        tk.Label(self,text="Origen documentos (carpeta con /static):",bg=BG,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=24,pady=(10,2))
        tk.Label(self,text="Comprime static\\comprobantes y static\\flota_docs si existen. Vacio = carpeta del gestor.",bg=BG,fg=GRIS,font=("Segoe UI",8)).pack(anchor="w",padx=24)
        frd=tk.Frame(self,bg=BG); frd.pack(fill="x",padx=24,pady=3)
        self.v_odoc=tk.StringVar(value=self.cfg.get("origen_docs",""))
        tk.Entry(frd,textvariable=self.v_odoc,font=("Segoe UI",9)).pack(side="left",fill="x",expand=True)
        tk.Button(frd,text="Elegir...",bg=AZUL,fg="white",relief="flat",font=("Segoe UI",9,"bold"),
                  cursor="hand2",command=self._eleg_docs).pack(side="left",padx=4)
        bf=tk.Frame(self,bg=BG); bf.pack(pady=18)
        tk.Button(bf,text="Probar conexion",bg=GRIS,fg="white",relief="flat",font=("Segoe UI",10,"bold"),
                  cursor="hand2",width=16,command=self._probar).pack(side="left",padx=6)
        tk.Button(bf,text="Guardar",bg=VERDE,fg="white",relief="flat",font=("Segoe UI",10,"bold"),
                  cursor="hand2",width=16,command=self._guardar).pack(side="left",padx=6)
        self._toggle_dump()
    def _toggle_dump(self):
        st="normal" if self.v_met.get()=="mysqldump" else "disabled"
        for w in self.fr_dump.winfo_children():
            try: w.configure(state=st)
            except Exception:
                for ch in w.winfo_children():
                    try: ch.configure(state=st)
                    except Exception: pass
    def _detectar(self):
        p=detectar_mysqldump()
        if p: self.v_dump.set(p); messagebox.showinfo("Detectado",f"mysqldump encontrado:\n{p}")
        else: messagebox.showwarning("No encontrado","No se encontro mysqldump.exe. Pone la ruta a mano o usa Python.")
    def _eleg(self):
        d=filedialog.askdirectory(title="Carpeta destino",initialdir=self.v_dest.get() or "C:\\")
        if d: self.v_dest.set(d)
    def _eleg_docs(self):
        d=filedialog.askdirectory(title="Carpeta con /static",initialdir=self.v_odoc.get() or self.v_dest.get() or "C:\\")
        if d: self.v_odoc.set(d)
    def _armar(self):
        c=dict(self.app.cfg)
        for k,var in self.v.items(): c[k]=var.get().strip()
        c["port"]=int(c.get("port") or 3306); c["dias"]=int(c.get("dias") or 7)
        c["metodo"]=self.v_met.get(); c["mysqldump"]=self.v_dump.get().strip()
        c["dest"]=self.v_dest.get().strip(); c["tmp"]=self.cfg.get("tmp") or os.path.join(APP_DIR,"_tmp")
        c["origen_docs"]=self.v_odoc.get().strip()
        return c
    def _probar(self):
        c=self._armar()
        try:
            pymysql.connect(host=c["host"],port=c["port"],user=c["user"],password=c["password"],
                            database=c["db"],charset="utf8mb4").close()
            messagebox.showinfo("Conexion","Conexion OK.")
        except Exception as e: messagebox.showerror("Conexion",f"Error:\n{e}")
    def _guardar(self):
        c=self._armar()
        if not c["dest"]: messagebox.showwarning("Falta destino","Elegi el destino."); return
        if c["metodo"]=="mysqldump" and not (c["mysqldump"] and os.path.exists(c["mysqldump"])):
            if not messagebox.askyesno("mysqldump","No se encontro mysqldump.exe en esa ruta.\nGuardar igual?"):
                return
        guardar_config(c); self.app.cfg=c; self.app.refrescar(); self.app.log("Config guardada.")
        messagebox.showinfo("Guardado","Configuracion guardada."); self.destroy()


class VentanaProg(tk.Toplevel):
    def __init__(self,app):
        super().__init__(app); self.app=app; self.cfg=dict(app.cfg)
        self.title("Programacion y Email"); self.geometry("540x520"); self.configure(bg=BG)
        self.transient(app); self.grab_set()
        tk.Label(self,text="Backup automatico diario",bg=BG,fg=AZUL_OSC,font=("Segoe UI",14,"bold")).pack(pady=(14,6))
        fh=tk.Frame(self,bg=BG); fh.pack(pady=4)
        tk.Label(fh,text="Hora (HH:MM):",bg=BG,font=("Segoe UI",10)).pack(side="left")
        self.v_hora=tk.StringVar(value=self.cfg.get("hora","03:00"))
        tk.Entry(fh,textvariable=self.v_hora,font=("Segoe UI",11),width=8).pack(side="left",padx=8)
        tk.Label(self,text="Aviso por Email (Gmail)",bg=BG,fg=AZUL_OSC,font=("Segoe UI",14,"bold")).pack(pady=(16,4))
        tk.Label(self,text="Gmail necesita 'Contraseña de aplicacion' (16 letras), no la normal.\n"
                 "myaccount.google.com -> Seguridad -> Contraseñas de aplicaciones",
                 bg=BG,fg=GRIS,font=("Segoe UI",8),justify="left").pack(padx=24,anchor="w")
        form=tk.Frame(self,bg=BG); form.pack(padx=24,fill="x",pady=6)
        self.v={}
        for i,(k,l) in enumerate([("mail_from","Gmail que envia:"),("mail_pass","Contraseña de aplicacion:"),("mail_to","Enviar aviso a:")]):
            tk.Label(form,text=l,bg=BG,font=("Segoe UI",10)).grid(row=i,column=0,sticky="w",pady=6)
            var=tk.StringVar(value=self.cfg.get(k,""))
            tk.Entry(form,textvariable=var,font=("Segoe UI",10),width=34,show="*" if k=="mail_pass" else "").grid(row=i,column=1,pady=6,padx=8)
            self.v[k]=var
        tk.Button(self,text="Enviar mail de prueba",bg=GRIS,fg="white",relief="flat",
                  font=("Segoe UI",10,"bold"),cursor="hand2",command=self._prueba).pack(pady=8)
        bf=tk.Frame(self,bg=BG); bf.pack(pady=10)
        tk.Button(bf,text="ACTIVAR backup automatico",bg=VERDE,fg="white",relief="flat",
                  font=("Segoe UI",11,"bold"),cursor="hand2",width=24,command=self._activar).pack(pady=4)
        tk.Button(bf,text="Desactivar",bg=ROJO,fg="white",relief="flat",
                  font=("Segoe UI",10,"bold"),cursor="hand2",width=24,command=self._desactivar).pack(pady=4)
    def _save(self):
        c=dict(self.app.cfg)
        for k,var in self.v.items(): c[k]=var.get().strip()
        c["hora"]=self.v_hora.get().strip() or "03:00"
        guardar_config(c); self.app.cfg=c; self.app.refrescar(); return c
    def _prueba(self):
        ok,d=enviar_mail(self._save(),"Prueba - Gestor Backup SOLVENTIUM","Mail de prueba. Si lo recibis, funciona.")
        messagebox.showinfo("Email","Mail de prueba enviado.") if ok else messagebox.showerror("Email",f"Error:\n{d}")
    def _activar(self):
        c=self._save()
        if not c.get("dest") or not c.get("password"):
            messagebox.showwarning("Falta","Configura base y destino primero."); return
        try:
            crear_tarea(c); self.app.log(f"Tarea creada (diaria {c['hora']}).")
            messagebox.showinfo("Activado",f"Backup automatico ACTIVADO, diario {c['hora']}.")
        except Exception as e:
            messagebox.showerror("Error",f"No se pudo crear la tarea:\n{e}\n\nAbri la app como administrador.")
    def _desactivar(self):
        borrar_tarea(); self.app.log("Tarea eliminada."); messagebox.showinfo("Ok","Backup automatico desactivado.")


if __name__=="__main__":
    App().mainloop()
