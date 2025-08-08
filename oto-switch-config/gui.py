import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import serial.tools.list_ports
import threading
from config_generator import generate_config
from serial_manager import SerialManager
import time
from tkinter import Toplevel, Checkbutton, IntVar

class PortSelector:
    def __init__(self, master, total_ports, update_callback):
        self.master = master
        self.total_ports = total_ports  # 28 veya 52
        self.update_callback = update_callback

        self.port_types = ["AP", "AP RESERVED", "IDARI", "IDARI RESERVED"]
        self.port_assignments = {ptype: [] for ptype in self.port_types}
        self.vars_by_type = {ptype: {} for ptype in self.port_types}

        self.build_ui()

    def build_ui(self):
        frame = tk.LabelFrame(self.master, text="Port Türü Seçimi", padx=10, pady=10)
        frame.pack(fill="x", padx=10, pady=5)

        for ptype in self.port_types:
            btn = tk.Button(frame, text=ptype, command=lambda t=ptype: self.open_selector(t))
            btn.pack(side="left", padx=5, pady=5)

    def open_selector(self, port_type):
        top = Toplevel(self.master)
        top.title(f"{port_type} Portlarını Seç")

        vars = self.vars_by_type[port_type]

        for i in range(1, self.total_ports + 1):
            state = "normal"
            for other_type in self.port_types:
                if other_type != port_type and i in self.port_assignments[other_type]:
                    state = "disabled"
                    break

            var = vars.get(i, IntVar(value=1 if i in self.port_assignments[port_type] else 0))
            chk = Checkbutton(top, text=str(i), variable=var, state=state,
                              command=lambda i=i, v=var, t=port_type: self.toggle_port(i, v, t))
            chk.grid(row=(i - 1) // 14, column=(i - 1) % 14, sticky="w")
            vars[i] = var

    def toggle_port(self, port_num, var, port_type):
        if var.get():
            if port_num not in self.port_assignments[port_type]:
                self.port_assignments[port_type].append(port_num)
        else:
            if port_num in self.port_assignments[port_type]:
                self.port_assignments[port_type].remove(port_num)

        self.update_callback(self.port_assignments)

    def get_port_map(self):
        return self.port_assignments


class OtoConfigGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Aidata Oto-Config")
        self.serial_manager = None

        self.port_assignments = {}
        self.build_gui()
        self.port_selector_frame = tk.Frame(self.root)
        self.port_selector_frame.pack(fill="x")
        self.create_port_selector(28)  # Varsayılan başta 28 port göster

    def build_gui(self):
        self.root.geometry("1000x750")
        form_frame = tk.LabelFrame(self.root, text="Giriş Bilgileri", padx=10, pady=10)
        form_frame.pack(fill="x", padx=10, pady=5)

        self.entries = {}
        labels = ["Okul Adı", "Tesis Kodu", "IP Adresi", "Switch No", "Router IP", "Okul Parametresi"]
        for i, label in enumerate(labels):
            row, col = divmod(i, 3)
            tk.Label(form_frame, text=label).grid(row=row, column=col * 2, sticky="e")
            entry = tk.Entry(form_frame, width=20)
            entry.grid(row=row, column=col * 2 + 1, padx=5, pady=3)
            self.entries[label] = entry

        row_offset = (len(labels) + 2) // 3

        tk.Label(form_frame, text="Switch Türü").grid(row=row_offset, column=0, sticky="e")
        self.switch_type = ttk.Combobox(
            form_frame,
            values=["1", "2", "3", "4"],
            state="readonly",
            width=25
        )
        self.switch_type.grid(row=row_offset, column=1, padx=5, pady=3)
        self.switch_type.current(0)
        self.switch_type.bind("<<ComboboxSelected>>", self.on_switch_type_change)


        tk.Label(form_frame, text="COM Port").grid(row=row_offset, column=2, sticky="e")
        self.port_select = ttk.Combobox(form_frame, values=self.get_ports(), state="readonly", width=18)
        self.port_select.grid(row=row_offset, column=3, padx=5, pady=3)

        self.start_btn = tk.Button(form_frame, text="Bağlan ve Başlat", command=self.start_process, bg="green", fg="white")
        self.start_btn.grid(row=row_offset, column=4, padx=10, pady=3)

        self.show_config_button = tk.Button(form_frame, text="Configi Göster", command=self.send_show_config_sequence, bg="green", fg="white")
        self.show_config_button.grid(row=row_offset, column=5, padx=5, pady=3)

        log_frame = tk.LabelFrame(self.root, text="Log Paneli", padx=10, pady=10)
        log_frame.pack(fill="both", expand=True, padx=10, pady=5)

        self.log_box = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, height=20, bg="black", fg="lime", font=("Courier", 10))
        self.log_box.pack(fill="both", expand=True)

        terminal_frame = tk.LabelFrame(self.root, text="Manuel Komut Terminali", padx=10, pady=5)
        terminal_frame.pack(fill="x", padx=10, pady=5)

        self.command_entry = tk.Entry(terminal_frame, width=100)
        self.command_entry.pack(side="left", padx=5)
        self.command_entry.bind("<Return>", self.handle_command_enter)

        self.send_btn = tk.Button(terminal_frame, text="Gönder", command=self.send_manual_command)
        self.send_btn.pack(side="left", padx=5)

    def get_ports(self):
        ports = serial.tools.list_ports.comports()
        return [port.device for port in ports]

    def print_log(self, message):
        self.log_box.insert(tk.END, f"{message}\n")
        self.log_box.see(tk.END)

    def create_port_selector(self, port_count):
        # Önce eski selector varsa yok et
        for widget in self.port_selector_frame.winfo_children():
            widget.destroy()

        self.port_selector = PortSelector(self.port_selector_frame, total_ports=port_count, update_callback=self.update_port_assignments)

    def on_switch_type_change(self, event=None):
        tur = self.switch_type.get()
        port_count = 52 if tur == "2" else 28
        self.create_port_selector(port_count)


    def send_manual_command(self):
        cmd = self.command_entry.get()
        if self.serial_manager and self.serial_manager.ser and cmd:
            self.serial_manager.send_line(cmd)
            self.print_log(f"[MANUAL] {cmd}")
            self.command_entry.delete(0, tk.END)

    def handle_command_enter(self, event):
        self.send_manual_command()

    def update_port_assignments(self, port_data):
        self.port_assignments = port_data

    def start_process(self):
        thread = threading.Thread(target=self.run_config_process)
        thread.daemon = True
        thread.start()

    def run_config_process(self):
        user_data = {
            "okul_adi": self.entries["Okul Adı"].get(),
            "tesis_kodu": self.entries["Tesis Kodu"].get(),
            "ip_adresi": self.entries["IP Adresi"].get(),
            "switch_no": self.entries["Switch No"].get(),
            "switch_turu": self.switch_type.get(),
            "serial_port": self.port_select.get(),
            "router_ip": self.entries["Router IP"].get(),
            "okul_parametresi": self.entries["Okul Parametresi"].get(),
            "port_assignments": self.port_assignments
        }


        if not all(user_data.values()):
            messagebox.showerror("Hata", "Lütfen tüm alanları doldurun.")
            return

        try:
            tur = int(user_data["switch_turu"].split()[0])
            port_haritasi = {1: 28, 2: 52, 3: 28, 4: 52}
            port_sayisi = port_haritasi.get(tur, 28)
            
            user_data["port_assignments"] = self.port_assignments
            config_path = generate_config(user_data)
            self.serial_manager = SerialManager(port=user_data["serial_port"], 
            log_callback=self.print_log)
            self.serial_manager.gui_logger = self.print_log
            self.serial_manager.open()

            self.serial_manager.wait_for_boot_menu_or_password()
            self.serial_manager.send_line("Admin@huawei.com")

            self.serial_manager.wait_for_prompt("Enter your choice(1-8):")
            self.serial_manager.send_line("7")
            self.serial_manager.send_enter()

            self.serial_manager.wait_for_prompt("(Y/N)")
            self.serial_manager.send_line("y")
            self.serial_manager.send_enter()

            self.serial_manager.wait_for_prompt("Enter your choice(1-8):")
            self.serial_manager.send_line("1")
            self.serial_manager.send_enter()

            self.serial_manager.wait_for_prompt("Press ENTER to get started.")
            self.serial_manager.send_enter()

            buffer = ""
            while True:
                output = self.serial_manager.read_output()
                if output:
                    buffer += output
                    self.serial_manager.log(output.strip())

                    if self.serial_manager.check_initial_password_prompt(buffer):
                        buffer = ""  # yakaladıysan sıfırla
                        time.sleep(1)
                        break


            self.serial_manager.wait_for_last_port(port_sayisi)
            
            time.sleep(5)
            self.serial_manager.send_enter() 

            time.sleep(5)
            self.serial_manager.wait_for_prompt(">")
            self.serial_manager.send_with_retry("reset saved-configuration")

            self.serial_manager.send_enter()

            self.serial_manager.wait_for_prompt("[Y/N]:")
            self.serial_manager.send_line("y")
            self.serial_manager.send_enter()
            self.serial_manager.send_line("reboot")
            self.serial_manager.send_enter()
            self.serial_manager.wait_for_prompt("[Y/N]:")
            self.serial_manager.send_line("n")
            self.serial_manager.send_enter()
            self.serial_manager.wait_for_prompt("[Y/N]:")
            self.serial_manager.send_line("y")
            self.serial_manager.send_enter()
            
            self.serial_manager.wait_for_boot_menu_or_password()
            self.serial_manager.send_line("Admin@huawei.com")

            self.serial_manager.wait_for_prompt("Enter your choice(1-8):")
            self.serial_manager.send_line("7")
            self.serial_manager.send_enter()
            self.serial_manager.wait_for_prompt("(Y/N)")
            self.serial_manager.send_line("y")
            self.serial_manager.send_enter()

            self.serial_manager.wait_for_prompt("Enter your choice(1-8):")
            self.serial_manager.send_line("1")
            self.serial_manager.send_enter()

            self.serial_manager.wait_for_prompt("Press ENTER to get started.")
            self.serial_manager.send_enter()

            buffer = ""
            start_time = time.time()
            password_checked = False

            while time.time() - start_time < 6:  # 5 saniye içinde bekle
                output = self.serial_manager.read_output()
                if output:
                    buffer += output
                    self.serial_manager.log(output.strip())

                    if self.serial_manager.check_initial_password_prompt(buffer):
                        # Şifre soruldu, cevap ver
                        self.serial_manager.send_line("n")  # ya da "y", ne gerekiyorsa
                        self.serial_manager.log("[>>] Şifre koymak istenmedi, 'n' gönderildi.")
                        password_checked = True
                        break

            if not password_checked:
                self.serial_manager.log("[~] Şifre sorusu gelmedi, doğrudan devam ediliyor.")

            
            self.serial_manager.wait_for_last_port(port_sayisi)

            time.sleep(3)
            self.serial_manager.send_enter()
            self.serial_manager.send_enter()
            self.serial_manager.send_config_file(config_path)
            self.print_log("[~] Konfigürasyon başarıyla yüklendi.")

            self.serial_manager.wait_for_prompt("]")

            # return ile çık
            self.serial_manager.send_line("return")
            self.print_log("[>>] return gönderildi, çıkılıyor...")
 
            self.serial_manager.wait_for_prompt(">") 
 
            self.serial_manager.send_line("save")
            self.serial_manager.wait_for_prompt("[Y/N]")
            self.serial_manager.send_line("y")
            self.serial_manager.wait_for_prompt("[Y/N]")
            self.serial_manager.send_line("y")

            self.serial_manager.wait_for_prompt(">" or "")
            self.print_log("[OK] Konfigürasyon başarıyla kaydedildi.")

            self.serial_manager.close()

        except Exception as e:
            self.print_log(f"[HATA] {str(e)}")


    def send_show_config_sequence(self):
        if not self.serial_manager or not self.serial_manager.ser:
            self.print_log("[HATA] Seri bağlantı bulunamadı.")
            return

        def run():
            try:
                self.print_log("[Başlatıldı] Config görüntüleme işlemi başlatılıyor...")

                self.serial_manager.wait_for_boot_menu_or_password()
                self.serial_manager.send_line("Admin@huawei.com")

                self.serial_manager.wait_for_prompt("Enter your choice(1-8):")
                self.serial_manager.send_line("7")
                self.serial_manager.send_enter()

                self.serial_manager.wait_for_prompt("(Y/N)")
                self.serial_manager.send_line("y")
                self.serial_manager.send_enter()

                self.serial_manager.wait_for_prompt("Enter your choice(1-8):")
                self.serial_manager.send_line("1")
                self.serial_manager.send_enter()

                self.serial_manager.wait_for_prompt("Press ENTER to get started.")
                time.sleep(1)
                self.serial_manager.send_enter()

                buffer = ""
                while True:
                    output = self.serial_manager.read_output()
                    if output:
                        buffer += output
                        self.serial_manager.log(output.strip())

                        if self.serial_manager.check_initial_password_prompt(buffer):
                            buffer = ""  # yakaladıysan sıfırla
                            time.sleep(1)
                            break

                self.serial_manager.wait_for_prompt(">", timeout=20)
                self.serial_manager.send_line("system-view")
                self.serial_manager.wait_for_prompt("]", timeout=5)
                self.serial_manager.send_line("display current-configuration")

                self.serial_manager.read_display_output_with_space_spam()

                self.print_log("[OK] Config gösterimi tamamlandı.")
            except Exception as e:
                self.print_log(f"[HATA] İşlem sırasında hata oluştu: {e}")

        threading.Thread(target=run).start()


class PortSelector:
    def __init__(self, master, total_ports, update_callback):
        self.master = master
        self.total_ports = total_ports  # 28 veya 52
        self.update_callback = update_callback

        self.port_types = ["AP", "AP RESERVED", "IDARI", "IDARI RESERVED", "DOWNLINK", "YEGITEK", "ET"]
        self.port_assignments = {ptype: [] for ptype in self.port_types}
        self.vars_by_type = {ptype: {} for ptype in self.port_types}

        self.build_ui()
        

    def build_ui(self):
        frame = tk.LabelFrame(self.master, text="Port Türü Seçimi", padx=10, pady=10)
        frame.pack(fill="x", padx=10, pady=5)

        for ptype in self.port_types:
            btn = tk.Button(frame, text=ptype, command=lambda t=ptype: self.open_selector(t))
            btn.pack(side="left", padx=5)

    def open_selector(self, port_type):
        top = Toplevel(self.master)
        top.title(f"{port_type} Portlarını Seç")

        vars = self.vars_by_type[port_type]

        for i in range(1, self.total_ports + 1):
            state = "normal"
            for other_type in self.port_types:
                if other_type != port_type and i in self.port_assignments[other_type]:
                    state = "disabled"
                    break

            var = vars.get(i, IntVar(value=1 if i in self.port_assignments[port_type] else 0))
            chk = Checkbutton(top, text=str(i), variable=var, state=state,
                              command=lambda i=i, v=var, t=port_type: self.toggle_port(i, v, t))
            chk.grid(row=(i - 1) // 14, column=(i - 1) % 14, sticky="w")
            vars[i] = var

    def toggle_port(self, port_num, var, port_type):
        if var.get():
            if port_num not in self.port_assignments[port_type]:
                self.port_assignments[port_type].append(port_num)
        else:
            if port_num in self.port_assignments[port_type]:
                self.port_assignments[port_type].remove(port_num)

        self.update_callback(self.port_assignments)

    def get_port_map(self):
        return self.port_assignments
    


if __name__ == "__main__":
    root = tk.Tk()
    app = OtoConfigGUI(root)
    root.mainloop()