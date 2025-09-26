# FINAL VERSION 2.5: viewmodel/gsm_viewmodel.py
import tkinter as tk
from tkinter import messagebox
import logging
import time
import re
import threading
import queue
from datetime import datetime

try:
    import serial
    import serial.tools.list_ports
    PYSERIAL_AVAILABLE = True
except ImportError:
    PYSERIAL_AVAILABLE = False

from models.gsm_model import GsmModel

class GsmViewModel:
    def __init__(self, model: GsmModel, root: tk.Tk):
        # --- This __init__ method is unchanged ---
        self.model = model
        self.root = root
        self.command_queue = queue.Queue()
        self.result_queue = queue.Queue()

        self.gsm_enabled = tk.BooleanVar()
        self.com_port = tk.StringVar()
        self.baud_rate = tk.StringVar()
        self.sms_template = tk.StringVar()
        self.test_mobile_number = tk.StringVar(value="9876543210")
        self.signal_strength_value = tk.IntVar(value=0)
        self.signal_strength_text = tk.StringVar(value="Signal: N/A")
        self.sim_status_text = tk.StringVar(value="SIM Status: Unknown")
        self.is_busy = tk.BooleanVar(value=False)
        self.connection_status = tk.StringVar(value="Status: Disconnected")
        self.manufacturer = tk.StringVar(value="N/A")
        self.modem_model = tk.StringVar(value="N/A")
        self.imei = tk.StringVar(value="N/A")
        self.network_operator = tk.StringVar(value="N/A")
        self.sent_sms_count = tk.IntVar(value=0)
        self.failed_sms_count = tk.IntVar(value=0)
        self.sms_log_data = []

        self.available_ports = self._get_available_ports()
        self.load_settings()
        self.load_sms_stats()

        self.worker_thread = threading.Thread(target=self._serial_worker, daemon=True)
        self.worker_thread.start()
        self._process_results()

    def _serial_worker(self):
        # --- This method is unchanged ---
        while True:
            task = self.command_queue.get()
            if task is None: break
            try:
                command_type, payload = task.get('type'), task.get('payload')
                if command_type in ('CHECK_SIM', 'CHECK_SIGNAL'):
                    response = self._execute_at_command(**payload)
                elif command_type == 'SEND_SMS':
                    self._execute_send_sms(**payload)
                    response = None 
                elif command_type == 'GET_DIAGNOSTICS':
                    response = {key: self._execute_at_command(command=cmd) for key, cmd in payload['commands'].items()}
                else:
                    logging.warning(f"Unknown command type: {command_type}"); continue
                self.result_queue.put({'status': 'success', 'type': command_type, 'response': response, 'payload': payload})
            except Exception as e:
                logging.error(f"Error during '{task.get('type')}': {e}")
                self.result_queue.put({'status': 'error', 'type': task.get('type'), 'error': str(e), 'payload': task.get('payload')})

    def _process_results(self):
        """
        --- THIS METHOD IS UPDATED ---
        Processes results from the worker thread. The is_busy flag is now turned off
        BEFORE any blocking message box is shown.
        """
        try:
            while not self.result_queue.empty():
                result = self.result_queue.get_nowait()
                
                # If the command queue is now empty, it means this is the last task.
                # We can turn off the busy indicator.
                if self.command_queue.empty():
                    self.is_busy.set(False)

                if result['status'] == 'error':
                    self.connection_status.set(f"Status: Error on {self.com_port.get()}")
                    if result['type'] == 'SEND_SMS':
                        payload = result['payload']
                        self._log_sms_and_update_counts(
                            recipient=payload['mobile_no'], message=payload['message'],
                            status='Failed', reason=result['error']
                        )
                    # Show the error message AFTER stopping the progress bar
                    messagebox.showerror("Error", result['error'])
                    continue

                # If we reach here, the task was a success
                self.connection_status.set(f"Status: Connected on {self.com_port.get()}")
                command_type, response, payload = result['type'], result['response'], result['payload']

                if command_type == 'CHECK_SIM': self._handle_sim_status_response(response)
                elif command_type == 'CHECK_SIGNAL': self._handle_signal_strength_response(response)
                elif command_type == 'GET_DIAGNOSTICS': self._handle_diagnostics_response(response)
                elif command_type == 'SEND_SMS':
                    self._log_sms_and_update_counts(
                        recipient=payload['mobile_no'], message=payload['message'], status='Sent'
                    )
                    # Show the success message AFTER stopping the progress bar
                    messagebox.showinfo("Success", f"SMS sent to {payload['mobile_no']}.")
        finally:
            # The finally block now only reschedules the check
            self.root.after(100, self._process_results)

    # --- All other methods below this line are unchanged ---
    
    def _get_available_ports(self):
        if not PYSERIAL_AVAILABLE: return ["pyserial not installed"]
        ports = [p.device for p in serial.tools.list_ports.comports()]
        return ports if ports else ["No Ports Found"]

    def refresh_com_ports(self):
        self.available_ports = self._get_available_ports()

    def load_sms_stats(self):
        self.sms_log_data = self.model.get_sms_logs()
        sent = sum(1 for log in self.sms_log_data if log['status'] == 'Sent')
        failed = len(self.sms_log_data) - sent
        self.sent_sms_count.set(sent)
        self.failed_sms_count.set(failed)

    def _log_sms_and_update_counts(self, recipient, message, status, reason="N/A"):
        log_entry = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "recipient": recipient, "status": status,
            "message": message, "details": reason
        }
        self.model.log_sms_attempt(log_entry)
        self.load_sms_stats()

    def _execute_at_command(self, command, read_timeout=2):
        port, baud = self.com_port.get(), int(self.baud_rate.get())
        with serial.Serial(port, baud, timeout=1) as ser:
            ser.flushInput()
            ser.flushOutput()
            ser.write(f"{command}\r\n".encode('utf-8'))
            response_lines = []
            start_time = time.time()
            while time.time() - start_time < read_timeout:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                if line:
                    response_lines.append(line)
                    if any(x in line for x in ["OK", "ERROR", ">"]): break
            return response_lines

    def load_settings(self):
        config = self.model.get_gsm_config()
        self.gsm_enabled.set(config.get('enabled', False))
        self.com_port.set(config.get('port', 'COM1'))
        self.baud_rate.set(str(config.get('baudrate', 9600)))
        self.sms_template.set(config.get('sms_template', ''))
        self.signal_strength_text.set("Signal: N/A")
        self.signal_strength_value.set(0)
        self.sim_status_text.set("SIM Status: Unknown")

    def save_settings(self):
        try:
            config = { 'enabled': self.gsm_enabled.get(), 'port': self.com_port.get(), 'baudrate': int(self.baud_rate.get()), 'sms_template': self.sms_template.get() }
            self.model.save_gsm_config(config)
            messagebox.showinfo("Success", "GSM settings saved successfully.")
        except Exception as e: messagebox.showerror("Error", f"An error occurred while saving: {e}")
    
    def _queue_task(self, task):
        if not self.gsm_enabled.get():
            messagebox.showwarning("Disabled", "GSM service is not enabled.")
            return
        self.is_busy.set(True)
        self.command_queue.put(task)

    def check_sim_status(self):
        self.sim_status_text.set("SIM Status: Checking...")
        self._queue_task({'type': 'CHECK_SIM', 'payload': {'command': 'AT+CPIN?'}})

    def _handle_sim_status_response(self, response):
        if any("+CPIN: READY" in line for line in response): self.sim_status_text.set("SIM Status: OK / Ready")
        else: self.sim_status_text.set("SIM Status: NOT DETECTED / ERROR")

    def check_signal_strength(self):
        self.signal_strength_text.set("Signal: Checking...")
        self.signal_strength_value.set(0)
        self._queue_task({'type': 'CHECK_SIGNAL', 'payload': {'command': 'AT+CSQ'}})
        
    def _handle_signal_strength_response(self, response):
        csq_line = next((line for line in response if line.startswith("+CSQ:")), None)
        if not csq_line: self.signal_strength_text.set("Signal: Parse Error"); return
        match = re.search(r'\+CSQ: (\d+),', csq_line)
        if not match: self.signal_strength_text.set("Signal: Parse Error"); return
        rssi = int(match.group(1))
        if rssi <= 1: text, value = "Signal: None", 5
        elif rssi < 10: text, value = "Signal: Poor", 25
        elif rssi < 15: text, value = "Signal: Fair", 50
        elif rssi < 20: text, value = "Signal: Good", 75
        else: text, value = "Signal: Excellent", 100
        self.signal_strength_text.set(f"{text} (RSSI: {rssi})")
        self.signal_strength_value.set(value)

    def send_test_sms(self):
        mobile_no = self.test_mobile_number.get().strip()
        if not mobile_no: messagebox.showwarning("Input Required", "Please enter a mobile number."); return
        if not messagebox.askyesno("Confirm", f"This will send a REAL SMS to {mobile_no}.\nProceed?"): return
        try:
            message_text = self.sms_template.get().format(vehicle_no='TEST-CAR', gross_weight=10000, tare_weight=2000, net_weight=8000, customer_name='Test Cust', material_name='Test Mat')
        except KeyError as e: messagebox.showerror("Template Error", f"The placeholder {e} is not valid."); return
        payload = {'mobile_no': mobile_no, 'message': message_text}
        self._queue_task({'type': 'SEND_SMS', 'payload': payload})

    def _execute_send_sms(self, mobile_no, message):
        port, baud = self.com_port.get(), int(self.baud_rate.get())
        with serial.Serial(port, baud, timeout=10) as ser: # Increased timeout for SMS
            ser.write(b"AT+CMGF=1\r\n"); ser.read(100)
            ser.write(f'AT+CMGS="{mobile_no}"\r\n'.encode('utf-8')); ser.read(100)
            ser.write(message.encode('utf-8')); ser.write(bytes([26]));
            response = ser.read(100)
            if b"+CMGS:" in response and b"OK" in response: return
            raise IOError(f"Failed to send SMS. Modem response: {response.decode()}")

    def get_modem_info(self):
        self.manufacturer.set("Querying..."); self.modem_model.set("Querying...")
        self.imei.set("Querying..."); self.network_operator.set("Querying...")
        commands = { 'manufacturer': 'AT+CGMI', 'model': 'AT+CGMM', 'imei': 'AT+CGSN', 'network': 'AT+COPS?' }
        self._queue_task({'type': 'GET_DIAGNOSTICS', 'payload': {'commands': commands}})

    def _handle_diagnostics_response(self, response_dict):
        def find_data_line(response_list, command_to_exclude):
            if not response_list: return "N/A"
            for line in response_list:
                if line and line.strip().upper() not in [command_to_exclude.upper(), "OK", "ERROR"]: return line.strip()
            return "N/A"
        self.manufacturer.set(find_data_line(response_dict.get('manufacturer'), 'AT+CGMI'))
        self.modem_model.set(find_data_line(response_dict.get('model'), 'AT+CGMM'))
        self.imei.set(find_data_line(response_dict.get('imei'), 'AT+CGSN'))
        net_res = response_dict.get('network', [])
        cops_line = next((line for line in net_res if line.startswith("+COPS:")), None)
        if cops_line:
            match = re.search(r'"([^"]+)"', cops_line)
            self.network_operator.set(match.group(1) if match else "Registered")
        else: self.network_operator.set("Not Registered")