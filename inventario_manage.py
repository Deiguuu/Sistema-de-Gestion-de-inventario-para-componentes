# inventory_manager_ascii.py
"""
Inventory Manager para bodega de componentes electronicos (version ASCII kawaii)
"""

import csv
import os
import pickle
from datetime import datetime
from typing import Dict, List, Optional
from colorama import Fore, Style, init
import time

init(autoreset=True)

DEFAULT_INVENTORY_FILE = "inventory.csv"
DEFAULT_ID_INDEX = "id_index.pkl"
DEFAULT_CATEGORY_INDEX = "category_index.pkl"
CSV_ENCODING = "utf-8"
CSV_EOL = "\n"


# ------------------------------------------------------------
# Clase principal 
# ------------------------------------------------------------
class InventoryManager:
    def __init__(self,
                 inventory_path: str = DEFAULT_INVENTORY_FILE,
                 id_index_path: str = DEFAULT_ID_INDEX,
                 category_index_path: str = DEFAULT_CATEGORY_INDEX,
                 rebuild_index_at_start: bool = True):
        self.inventory_path = inventory_path
        self.id_index_path = id_index_path
        self.category_index_path = category_index_path

        self.id_index: Dict[str, int] = {}
        self.category_index: Dict[str, List[str]] = {}

        if not os.path.exists(self.inventory_path):
            open(self.inventory_path, "wb").close()

        if not self._load_indexes() or rebuild_index_at_start:
            self.rebuild_indexes()

    def _load_indexes(self) -> bool:
        loaded = True
        if os.path.exists(self.id_index_path) and os.path.exists(self.category_index_path):
            try:
                with open(self.id_index_path, "rb") as f:
                    self.id_index = pickle.load(f)
                with open(self.category_index_path, "rb") as f:
                    self.category_index = pickle.load(f)
            except Exception:
                loaded = False
        else:
            loaded = False
        return loaded

    def _save_indexes(self) -> None:
        with open(self.id_index_path, "wb") as f:
            pickle.dump(self.id_index, f)
        with open(self.category_index_path, "wb") as f:
            pickle.dump(self.category_index, f)

    def _decode_line(self, bline: bytes) -> str:
        return bline.decode(CSV_ENCODING).rstrip("\r\n")

    def _parse_line(self, line: str) -> Dict[str, str]:
        reader = csv.reader([line])
        row = next(reader)
        if len(row) != 6:
            raise ValueError("Linea CSV invalida.")
        return {
            "id": row[0],
            "nombre": row[1],
            "fabricante": row[2],
            "categoria": row[3],
            "cantidad": row[4],
            "fecha_entrada": row[5]
        }

    def _format_record(self, rec: Dict[str, str]) -> bytes:
        output = ",".join([
            rec["id"],
            rec["nombre"],
            rec["fabricante"],
            rec["categoria"],
            str(rec["cantidad"]),
            rec["fecha_entrada"]
        ]) + CSV_EOL
        return output.encode(CSV_ENCODING)

    def rebuild_indexes(self) -> None:
        self.id_index = {}
        self.category_index = {}
        with open(self.inventory_path, "rb") as f:
            while True:
                offset = f.tell()
                bline = f.readline()
                if not bline:
                    break
                try:
                    line = self._decode_line(bline)
                    if not line.strip():
                        continue
                    rec = self._parse_line(line)
                    rec_id = rec["id"]
                    category = rec["categoria"]
                    if rec_id not in self.id_index:
                        self.id_index[rec_id] = offset
                    if category not in self.category_index:
                        self.category_index[category] = []
                    if rec_id not in self.category_index[category]:
                        self.category_index[category].append(rec_id)
                except Exception:
                    continue
        self._save_indexes()

    def add_component(self, id_parte, nombre, fabricante, categoria, cantidad, fecha_entrada):
        if id_parte in self.id_index:
            raise ValueError(f"El ID '{id_parte}' ya existe en el inventario.")
        rec = {
            "id": id_parte,
            "nombre": nombre,
            "fabricante": fabricante,
            "categoria": categoria,
            "cantidad": str(int(cantidad)),
            "fecha_entrada": fecha_entrada
        }
        bline = self._format_record(rec)
        with open(self.inventory_path, "ab") as f:
            offset = f.tell()
            f.write(bline)
        self.id_index[id_parte] = offset
        self.category_index.setdefault(categoria, []).append(id_parte)
        self._save_indexes()

    def read_sequential(self) -> List[Dict[str, str]]:
        registros = []
        with open(self.inventory_path, "rb") as f:
            while True:
                bline = f.readline()
                if not bline:
                    break
                if not bline.strip():
                    continue
                line = self._decode_line(bline)
                try:
                    rec = self._parse_line(line)
                    registros.append(rec)
                except Exception:
                    continue
        return registros

    def search_by_id_seek(self, id_parte: str) -> Optional[Dict[str, str]]:
        if id_parte not in self.id_index:
            return None
        offset = self.id_index[id_parte]
        with open(self.inventory_path, "rb") as f:
            f.seek(offset)
            bline = f.readline()
            if not bline:
                return None
            line = self._decode_line(bline)
            rec = self._parse_line(line)
            return rec

    def search_by_category(self, category: str) -> List[Dict[str, str]]:
        results = []
        ids = self.category_index.get(category, [])
        for id_parte in ids:
            rec = self.search_by_id_seek(id_parte)
            if rec:
                results.append(rec)
        return results

    def list_low_stock(self, threshold: int = 10) -> List[Dict[str, str]]:
        low = []
        for rec in self.read_sequential():
            try:
                if int(rec["cantidad"]) < threshold:
                    low.append(rec)
            except Exception:
                continue
        return low

    def filter_by_date_range(self, date_from: str, date_to: str) -> List[Dict[str, str]]:
        dt_from = datetime.strptime(date_from, "%Y-%m-%d").date()
        dt_to = datetime.strptime(date_to, "%Y-%m-%d").date()
        out_of_range = []
        for rec in self.read_sequential():
            try:
                rec_date = datetime.strptime(rec["fecha_entrada"], "%Y-%m-%d").date()
            except Exception:
                continue
            if not (dt_from <= rec_date <= dt_to):
                out_of_range.append(rec)
        return out_of_range

    @staticmethod
    def pretty_print_rec(rec: Dict[str, str]) -> None:
        print(Fore.LIGHTMAGENTA_EX + f"ID: {rec['id']}")
        print(Fore.LIGHTCYAN_EX + f"Nombre: {rec['nombre']}")
        print(Fore.LIGHTYELLOW_EX + f"Fabricante: {rec['fabricante']}")
        print(Fore.LIGHTGREEN_EX + f"Categoria: {rec['categoria']}")
        print(Fore.LIGHTBLUE_EX + f"Cantidad: {rec['cantidad']}")
        print(Fore.LIGHTWHITE_EX + f"Fecha ultima entrada: {rec['fecha_entrada']}")
        print(Fore.LIGHTMAGENTA_EX + "-" * 40)


# ------------------------------------------------------------
# Interfaz ASCII amigable
# ------------------------------------------------------------
def print_header():
    print(Fore.LIGHTMAGENTA_EX + "+-------------------------------+")
    print(Fore.LIGHTMAGENTA_EX + "|      SISTEMA DE INVENTARIO    |")
    print(Fore.LIGHTMAGENTA_EX + "|-------------------------------|") 
    time.sleep(0.7)


def run_demo_cli():
    print_header()
    im = InventoryManager(rebuild_index_at_start=True)
    print(Fore.LIGHTYELLOW_EX + "Inventario cargado correctamente.")
    while True:
        print(Fore.LIGHTMAGENTA_EX + "\nSeleccione una opcion:")
        print(Fore.LIGHTCYAN_EX + "1. Agregar componente")
        print("2. Listar todos")
        print("3. Buscar por ID")
        print("4. Buscar por categoria")
        print("5. Mostrar stock bajo (<10)")
        print("6. Filtrar por rango de fechas")
        print("7. Reconstruir indices")
        print(Fore.LIGHTRED_EX + "0. Salir")
        print(Fore.LIGHTMAGENTA_EX + "-" * 44)

        opt = input(Fore.LIGHTWHITE_EX + "Opcion: ").strip()
        if opt == "1":
            try:
                idp = input("ID de parte: ").strip()
                nombre = input("Nombre: ").strip()
                fab = input("Fabricante: ").strip()
                cat = input("Categoria: ").strip()
                cantidad = int(input("Cantidad: ").strip())
                fecha = input("Fecha (YYYY-MM-DD): ").strip()
                _ = datetime.strptime(fecha, "%Y-%m-%d")
                im.add_component(idp, nombre, fab, cat, cantidad, fecha)
                print(Fore.LIGHTGREEN_EX + "Componente agregado correctamente.")
            except Exception as e:
                print(Fore.LIGHTRED_EX + f"Error: {e}")
        elif opt == "2":
            regs = im.read_sequential()
            print(Fore.LIGHTCYAN_EX + f"\nTotal registros: {len(regs)}")
            for r in regs:
                im.pretty_print_rec(r)
        elif opt == "3":
            idq = input("ID a buscar: ").strip()
            rec = im.search_by_id_seek(idq)
            if rec:
                print(Fore.LIGHTGREEN_EX + "Registro encontrado:")
                im.pretty_print_rec(rec)
            else:
                print(Fore.LIGHTRED_EX + "No encontrado.")
        elif opt == "4":
            cat = input("Categoria a buscar: ").strip()
            results = im.search_by_category(cat)
            print(Fore.LIGHTCYAN_EX + f"Encontrados: {len(results)}")
            for r in results:
                im.pretty_print_rec(r)
        elif opt == "5":
            low = im.list_low_stock(10)
            print(Fore.LIGHTRED_EX + f"Componentes con poco stock: {len(low)}")
            for r in low:
                im.pretty_print_rec(r)
        elif opt == "6":
            df = input("Fecha desde (YYYY-MM-DD): ").strip()
            dt = input("Fecha hasta (YYYY-MM-DD): ").strip()
            out = im.filter_by_date_range(df, dt)
            print(Fore.LIGHTMAGENTA_EX + f"Fuera del rango ({df} - {dt}): {len(out)}")
            for r in out:
                im.pretty_print_rec(r)
        elif opt == "7":
            im.rebuild_indexes()
            print(Fore.LIGHTGREEN_EX + "Indices reconstruidos correctamente.")
        elif opt == "0":
            print(Fore.LIGHTMAGENTA_EX + "Gracias por usar el sistema kawaii ASCII. Hasta pronto.")
            break
        else:
            print(Fore.LIGHTRED_EX + "Opcion invalida.")


if __name__ == "__main__":
    run_demo_cli()
