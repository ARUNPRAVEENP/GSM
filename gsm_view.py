# Save this file as: view/gsm_view.py
import tkinter as tk
from tkinter import ttk, messagebox
import ttkbootstrap as bs
from datetime import date

class ReportWindow(tk.Toplevel):
    """A window for displaying detailed SMS logs with filtering."""
    def __init__(self, parent, view_model):
        super().__init__(parent)
        self.view_model = view_model
        
        self.title("SMS Log Report")
        self.geometry("850x600")
        
        main_frame = bs.Frame(self, padding=10)
        main_frame.pack(fill="both", expand=True)
        
        filter_frame = bs.Labelframe(main_frame, text="Filter Logs (Max 3 day range)", padding=10)
        filter_frame.pack(fill="x", pady=(0, 10))

        bs.Label(filter_frame, text="Start Date:").pack(side="left", padx=(0, 5))
        self.start_date_entry = bs.DateEntry(filter_frame, bootstyle="primary", startdate=date.today())
        self.start_date_entry.pack(side="left")
        
        bs.Label(filter_frame, text="End Date:").pack(side="left", padx=(15, 5))
        self.end_date_entry = bs.DateEntry(filter_frame, bootstyle="primary", startdate=date.today())
        self.end_date_entry.pack(side="left")

        filter_btn = bs.Button(filter_frame, text="Apply Filter", command=self.apply_filter)
        filter_btn.pack(side="left", padx=(15, 5))
        
        clear_btn = bs.Button(filter_frame, text="Clear", command=self.clear_filter, bootstyle="secondary")
        clear_btn.pack(side="left")

        tree_frame = bs.Frame(main_frame)
        tree_frame.pack(fill="both", expand=True)
        
        columns = ("timestamp", "recipient", "status", "message")
        self.tree = bs.Treeview(tree_frame, columns=columns, show="headings", bootstyle="primary")
        
        self.tree.heading("timestamp", text="Timestamp"); self.tree.column("timestamp", width=150)
        self.tree.heading("recipient", text="Recipient"); self.tree.column("recipient", width=120)
        self.tree.heading("status", text="Status"); self.tree.column("status", width=80, anchor="center")
        self.tree.heading("message", text="Message"); self.tree.column("message", width=450)
        
        vsb = bs.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        hsb = bs.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        vsb.pack(side="right", fill="y"); hsb.pack(side="bottom", fill="x")
        self.tree.pack(side="left", fill="both", expand=True)

        self.populate_data(self.view_model.sms_log_data)

    def apply_filter(self):
        """Gets dates, asks ViewModel to filter, and updates the tree."""
        try:
            # --- FIX IS HERE: Removed '.entry' from these two lines ---
            start_date = self.start_date_entry.get_date()
            end_date = self.end_date_entry.get_date()
            
            filtered_data = self.view_model.get_filtered_sms_logs(start_date, end_date)
            self.populate_data(filtered_data)
        except ValueError as e:
            messagebox.showerror("Filter Error", str(e), parent=self)

    def clear_filter(self):
        """Resets the tree to show all logs."""
        self.populate_data(self.view_model.sms_log_data)

    def populate_data(self, data_source):
        """Clears and fills the tree with data from the given source."""
        for i in self.tree.get_children(): self.tree.delete(i)
        
        for log_entry in data_source:
            tag = "success" if log_entry['status'] == "Sent" else "danger"
            self.tree.insert("", "end", values=(
                log_entry['timestamp'], log_entry['recipient'],
                log_entry['status'], log_entry['message']
            ), tags=(tag,))
        
        self.tree.tag_configure("success", foreground="green")
        self.tree.tag_configure("danger", foreground="red")

class GsmView(bs.Frame):
    def __init__(self, parent, view_model: "GsmViewModel"):
        super().__init__(parent, padding=20)
        self.view_model = view_model
        
        self.sim_status_label = None 
        self.port_combo = None
        self.action_buttons = []
        self.progress_bar = None
        
        self.create_widgets()
        self.setup_traces()
        self.progress_bar.pack_forget()

    def create_widgets(self):
        main_frame = bs.Labelframe(self, text="GSM Modem Settings (for SMS)", padding=20)
        main_frame.pack(fill="x", expand=False, pady=(0, 5))
        main_frame.columnconfigure(1, weight=1)
        bs.Checkbutton(main_frame, text="Enable GSM Module", variable=self.view_model.gsm_enabled, bootstyle="success-round-toggle").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 25))
        bs.Label(main_frame, text="COM Port:").grid(row=1, column=0, sticky="w", padx=(0, 15), pady=5)
        self.port_combo = bs.Combobox(main_frame, textvariable=self.view_model.com_port, values=self.view_model.available_ports, state="readonly")
        self.port_combo['postcommand'] = self.update_port_dropdown
        self.port_combo.grid(row=1, column=1, sticky="ew", pady=5)
        bs.Button(main_frame, text="⟳", command=self.view_model.refresh_com_ports, bootstyle="secondary-outline", width=3).grid(row=1, column=2, padx=(5, 0), pady=5)
        bs.Label(main_frame, text="Baud Rate:").grid(row=2, column=0, sticky="w", padx=(0, 15), pady=5)
        bs.Combobox(main_frame, textvariable=self.view_model.baud_rate, values=["9600", "19200", "38400", "57600", "115200"], state="readonly").grid(row=2, column=1, columnspan=2, sticky="ew", pady=5)
        template_frame = bs.Labelframe(main_frame, text="SMS Message Template", padding=15)
        template_frame.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(25, 10))
        bs.Entry(template_frame, textvariable=self.view_model.sms_template, font=("Courier", 10)).pack(fill="x", expand=True)

        self.progress_bar = bs.Progressbar(self, mode='indeterminate', bootstyle="striped-success")
        self.progress_bar.pack(fill='x', pady=5, expand=False)
        
        test_frame = bs.Labelframe(self, text="Testing & Diagnostics", padding=20)
        test_frame.pack(fill="x", expand=False, pady=(5, 5))
        test_frame.columnconfigure(1, weight=1)
        bs.Label(test_frame, text="Test Mobile No:").grid(row=0, column=0, padx=(0, 10), pady=5, sticky="w")
        bs.Entry(test_frame, textvariable=self.view_model.test_mobile_number).grid(row=0, column=1, sticky="ew", pady=5)
        sms_btn = bs.Button(test_frame, text="Send Test SMS", command=self.view_model.send_test_sms, bootstyle="info-outline")
        sms_btn.grid(row=0, column=2, padx=(10, 0), pady=5)
        bs.Label(test_frame, text="Signal Strength:").grid(row=1, column=0, padx=(0, 10), pady=5, sticky="w")
        bs.Progressbar(test_frame, variable=self.view_model.signal_strength_value, bootstyle="success").grid(row=1, column=1, sticky="ew", pady=5)
        bs.Label(test_frame, textvariable=self.view_model.signal_strength_text).grid(row=2, column=1, sticky="w")
        sig_btn = bs.Button(test_frame, text="Check Signal", command=self.view_model.check_signal_strength)
        sig_btn.grid(row=1, column=2, padx=(10, 0), pady=5, rowspan=2, sticky="ns")
        bs.Label(test_frame, text="SIM Card Status:").grid(row=3, column=0, padx=(0,10), pady=5, sticky="w")
        self.sim_status_label = bs.Label(test_frame, textvariable=self.view_model.sim_status_text)
        self.sim_status_label.grid(row=3, column=1, sticky="ew", pady=5)
        sim_btn = bs.Button(test_frame, text="Check SIM", command=self.view_model.check_sim_status)
        sim_btn.grid(row=3, column=2, padx=(10, 0), pady=5)
        
        info_frame = bs.Labelframe(self, text="Modem & Network Information", padding=20)
        info_frame.pack(fill="both", expand=True, pady=5)
        info_frame.columnconfigure(1, weight=1); info_frame.columnconfigure(3, weight=1)
        bs.Label(info_frame, text="Manufacturer:").grid(row=0, column=0, sticky="w", pady=2)
        bs.Entry(info_frame, textvariable=self.view_model.manufacturer, state="readonly").grid(row=0, column=1, sticky="ew", padx=(5, 20), pady=2)
        bs.Label(info_frame, text="Model:").grid(row=0, column=2, sticky="w", pady=2)
        bs.Entry(info_frame, textvariable=self.view_model.modem_model, state="readonly").grid(row=0, column=3, sticky="ew", padx=(5, 0), pady=2)
        bs.Label(info_frame, text="IMEI:").grid(row=1, column=0, sticky="w", pady=2)
        bs.Entry(info_frame, textvariable=self.view_model.imei, state="readonly").grid(row=1, column=1, sticky="ew", padx=(5, 20), pady=2)
        bs.Label(info_frame, text="Network:").grid(row=1, column=2, sticky="w", pady=2)
        bs.Entry(info_frame, textvariable=self.view_model.network_operator, state="readonly").grid(row=1, column=3, sticky="ew", padx=(5, 0), pady=2)
        diag_btn = bs.Button(info_frame, text="Get Modem Info", command=self.view_model.get_modem_info)
        diag_btn.grid(row=2, column=0, columnspan=4, pady=(15, 0))
        
        button_frame = bs.Frame(self)
        button_frame.pack(side="bottom", pady=(10, 0), fill="x")
        save_btn = bs.Button(button_frame, text="Save Settings", command=self.view_model.save_settings, bootstyle="success")
        save_btn.pack(side="right")
        report_btn = bs.Button(button_frame, text="View SMS Reports", command=self.open_report_window)
        report_btn.pack(side="right", padx=(0, 10))
        
        self.action_buttons.extend([sms_btn, sig_btn, sim_btn, diag_btn, report_btn])

        status_bar = bs.Frame(self, bootstyle="primary")
        status_bar.pack(side="bottom", fill="x", pady=(10, 0))
        bs.Label(status_bar, textvariable=self.view_model.connection_status, anchor="w", bootstyle="inverse-primary", padding=(10, 5)).pack(side="left")
        counts_frame = bs.Frame(status_bar, bootstyle="primary")
        counts_frame.pack(side="right", padx=10)
        bs.Label(counts_frame, textvariable=self.view_model.failed_sms_count, bootstyle="inverse-danger", font="-weight bold").pack(side="right", padx=(2,0))
        bs.Label(counts_frame, text="Failed:", bootstyle="inverse-primary").pack(side="right")
        bs.Label(counts_frame, textvariable=self.view_model.sent_sms_count, bootstyle="inverse-success", font="-weight bold").pack(side="right", padx=(5,0))
        bs.Label(counts_frame, text="Sent:", bootstyle="inverse-primary").pack(side="right")

    def open_report_window(self):
        self.view_model.load_sms_stats()
        report_win = ReportWindow(self.winfo_toplevel(), self.view_model)
        report_win.transient(self)

    def update_port_dropdown(self):
        self.port_combo['values'] = self.view_model.available_ports

    def setup_traces(self):
        self.view_model.sim_status_text.trace_add("write", self._on_sim_status_change)
        self.view_model.is_busy.trace_add("write", self._on_busy_change)

    def _on_sim_status_change(self, *args):
        status = self.view_model.sim_status_text.get()
        if "OK" in status: self.sim_status_label.configure(bootstyle="success")
        elif "NOT DETECTED" in status or "FAILED" in status: self.sim_status_label.configure(bootstyle="danger")
        elif "Checking" in status: self.sim_status_label.configure(bootstyle="info")
        else: self.sim_status_label.configure(bootstyle="secondary")
        
    def _on_busy_change(self, *args):
        is_busy = self.view_model.is_busy.get()
        new_state = "disabled" if is_busy else "normal"
        if is_busy:
            self.progress_bar.pack(fill='x', pady=5, expand=False)
            self.progress_bar.start(10)
        else:
            self.progress_bar.stop()
            self.progress_bar.pack_forget()

        for button in self.action_buttons:
            if button.winfo_exists():
                button.configure(state=new_state)

if __name__ == "__main__":
    import sys, os
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, project_root)
    from viewmodel.gsm_viewmodel import GsmViewModel
    from models.gsm_model import GsmModel
    
    root = bs.Window(themename="cosmo")
    root.title("GSM Control Panel (Standalone)")
    root.geometry("750x900")
    
    gsm_model = GsmModel()
    gsm_view_model = GsmViewModel(gsm_model, root)
    gsm_view = GsmView(root, gsm_view_model)
    gsm_view.pack(fill="both", expand=True)
    
    root.mainloop()