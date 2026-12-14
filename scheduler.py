import time
import subprocess
import os
import sys
from datetime import datetime

# Fix encoding para console Windows
if sys.stdout and hasattr(sys.stdout, 'reconfigure') and sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# Intervalo de atualização dos dados (em segundos)
DATA_UPDATE_INTERVAL = 5 * 60  # 5 minutos

# Intervalo de envio de WhatsApp (em segundos)
WHATSAPP_INTERVAL = 1 * 60 * 60  # 1 hora

last_whatsapp_time = None

def run_scraper():
    """Executa o scraper completo (baixa dados + processa + enriquece CSVs)"""
    timestamp = datetime.now().strftime('%d/%m/%Y %H:%M:%S')
    print(f"\n[{timestamp}] Iniciando coleta de dados (scraper)...")
    try:
        # Usamos sys.executable para garantir que usamos o mesmo Python do scheduler
        process = subprocess.Popen(
            [sys.executable, "-u", "scraper.py", "--no-whatsapp"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )

        print(f"    [SCHEDULER] Processo iniciado (PID: {process.pid}). Aguardando saída...")

        # Lê a saída linha por linha enquanto o processo executa
        for line in process.stdout:
            print(f"    {line.strip()}")
        
        process.wait(timeout=150) # Aumentado um pouco o timeout

        if process.returncode == 0:
            print(f"[{datetime.now().strftime('%d/%m/%Y %H:%M:%S')}] ✓ Dados atualizados com sucesso.")
            return True
        else:
            print(f"[{datetime.now().strftime('%d/%m/%Y %H:%M:%S')}] ✗ Erro na atualização (Código {process.returncode}).")
            return False
    except subprocess.TimeoutExpired:
        print(f"[{datetime.now().strftime('%d/%m/%Y %H:%M:%S')}] ✗ Timeout: scraper demorou mais de 150s")
        return False
    except Exception as e:
        print(f"[{datetime.now().strftime('%d/%m/%Y %H:%M:%S')}] ✗ Falha crítica: {e}")
        return False

def sync_to_supabase():
    """Envia os dados atualizados (dashboard.json e ral_report.json) para o Supabase Storage"""
    timestamp = datetime.now().strftime('%d/%m/%Y %H:%M:%S')
    print(f"[{timestamp}] Sincronizando dados com o Supabase...")
    try:
        from supabase_sync import sync_all_data
        return sync_all_data()
    except Exception as e:
        print(f"[{timestamp}] ✗ Falha na sincronização com Supabase: {e}")
        return False

def send_whatsapp():
    """Envia notificação WhatsApp com os dados atuais"""
    global last_whatsapp_time
    timestamp = datetime.now().strftime('%d/%m/%Y %H:%M:%S')
    print(f"[{timestamp}] Enviando WhatsApp...")
    try:
        result = subprocess.run(
            [sys.executable, "-c", 
             "import json; from whatsapp_sender import send_whatsapp_summary; "
             "stats=json.load(open('public/data/dashboard.json','r',encoding='utf-8')); "
             "send_whatsapp_summary(stats)"],
            capture_output=True, text=True, timeout=45
        )
        out_msg = (result.stdout or "").strip()
        err_msg = (result.stderr or "").strip()
        
        if result.returncode == 0 and "[OK]" in out_msg:
            last_whatsapp_time = datetime.now()
            print(f"[{datetime.now().strftime('%d/%m/%Y %H:%M:%S')}] ✓ WhatsApp enviado!")
            if out_msg:
                print(f"    {out_msg}")
        else:
            print(f"[{datetime.now().strftime('%d/%m/%Y %H:%M:%S')}] ✗ Erro WhatsApp:")
            if out_msg:
                print(f"    {out_msg}")
            if err_msg:
                print(f"    {err_msg[:300]}")
    except Exception as e:
        print(f"[{datetime.now().strftime('%d/%m/%Y %H:%M:%S')}] ✗ Falha WhatsApp: {e}")

def should_send_whatsapp():
    """Verifica se já passou tempo suficiente para enviar WhatsApp"""
    global last_whatsapp_time
    if last_whatsapp_time is None:
        return True
    elapsed = (datetime.now() - last_whatsapp_time).total_seconds()
    return elapsed >= WHATSAPP_INTERVAL

if __name__ == "__main__":
    print("=" * 50)
    print("  SIR Scheduler")
    print(f"  Atualização de dados: a cada {DATA_UPDATE_INTERVAL // 60} minutos")
    print(f"  Envio de WhatsApp: a cada {WHATSAPP_INTERVAL // 3600} horas")
    print("  Sync de dados: Supabase Storage (a cada atualização)")
    print("=" * 50)
    
    while True:
        success = run_scraper()
        
        if success:
            sync_to_supabase()
            
            if should_send_whatsapp():
                send_whatsapp()
        
        next_run = datetime.now().strftime('%H:%M:%S')
        mins = DATA_UPDATE_INTERVAL // 60
        print(f"\n⏳ Próxima atualização em {mins} minutos... (última: {next_run})")
        time.sleep(DATA_UPDATE_INTERVAL)
