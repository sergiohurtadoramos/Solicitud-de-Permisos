"""Punto de entrada de escritorio. No aplica migraciones al iniciar."""
import sys

if __name__=="__main__":
    try:
        from interfaz.aplicacion import Aplicacion
        Aplicacion().mainloop()
    except Exception as error:
        try:
            import tkinter as tk
            from tkinter import messagebox
            from servicios.registro import error_tecnico
            error_tecnico(error,"inicio")
            ventana=tk.Tk();ventana.withdraw()
            messagebox.showerror("Migrival: inicio","No se pudo iniciar Migrival. Ejecute ejecutar.cmd para comprobar dependencias. Revise el manual técnico y el registro local.",parent=ventana)
            ventana.destroy()
        except Exception:
            print("No se pudo iniciar Migrival. Compruebe Python con Tkinter y requirements.txt.",file=sys.stderr)
        raise SystemExit(1)
