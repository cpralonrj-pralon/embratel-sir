"""
Sincronização dos arquivos de dados JSON (dashboard.json e ral_report.json)
com o Supabase Storage (bucket público).
"""
import os
import sys
import requests
from datetime import datetime


def _load_dotenv(env_path=".env"):
    """Carrega variáveis de um arquivo .env local sem depender de pacotes externos."""
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = val
    except Exception as e:
        print(f"[AVISO] Não foi possível ler {env_path}: {e}")


def get_config():
    """Retorna (supabase_url, secret_key, bucket) a partir das variáveis de ambiente/.env."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    _load_dotenv(os.path.join(base_dir, ".env"))
    _load_dotenv(".env")

    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    bucket = os.environ.get("SUPABASE_BUCKET", "sir-data").strip()

    if not url or not secret_key:
        raise RuntimeError(
            "Credenciais Supabase ausentes. Configure SUPABASE_URL e SUPABASE_SECRET_KEY no arquivo .env."
        )
    return url, secret_key, bucket


def ensure_bucket_exists(url, secret_key, bucket):
    """Garante que o bucket público exista no Supabase Storage."""
    headers = {
        "apikey": secret_key,
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/json",
    }
    check_res = requests.get(f"{url}/storage/v1/bucket/{bucket}", headers=headers, timeout=15)
    if check_res.status_code == 200:
        return True

    payload = {
        "id": bucket,
        "name": bucket,
        "public": True,
        "allowed_mime_types": ["application/json", "text/csv", "text/plain"],
    }
    create_res = requests.post(f"{url}/storage/v1/bucket", headers=headers, json=payload, timeout=15)
    if create_res.status_code in (200, 201):
        print(f"[SUPABASE] Bucket público '{bucket}' criado com sucesso.")
        return True

    # 409 = bucket já existe
    if create_res.status_code == 409:
        return True

    raise RuntimeError(f"Erro ao criar bucket '{bucket}': HTTP {create_res.status_code} - {create_res.text[:300]}")


def upload_file(local_path, remote_name, content_type="application/json; charset=utf-8"):
    """Envia/sobrescreve um arquivo no bucket do Supabase Storage."""
    if not os.path.exists(local_path):
        print(f"[SUPABASE] Aviso: arquivo local não encontrado: {local_path}")
        return False

    url, secret_key, bucket = get_config()
    endpoint = f"{url}/storage/v1/object/{bucket}/{remote_name}"
    headers = {
        "apikey": secret_key,
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": content_type,
        "x-upsert": "true",
        "cache-control": "max-age=0",
    }

    with open(local_path, "rb") as f:
        data = f.read()

    res = requests.post(endpoint, headers=headers, data=data, timeout=30)
    if res.status_code in (200, 201):
        size_kb = len(data) / 1024
        print(f"[SUPABASE] ✓ {remote_name} enviado ({size_kb:.1f} KB)")
        return True

    print(f"[SUPABASE] ✗ Erro ao enviar {remote_name}: HTTP {res.status_code} - {res.text[:300]}")
    return False


def sync_all_data():
    """Envia dashboard.json e ral_report.json atualizados para o Supabase Storage."""
    timestamp = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    try:
        url, secret_key, bucket = get_config()
        ensure_bucket_exists(url, secret_key, bucket)

        files_to_sync = [
            ("public/data/dashboard.json", "dashboard.json", "application/json; charset=utf-8"),
            ("public/data/ral_report.json", "ral_report.json", "application/json; charset=utf-8"),
        ]

        all_ok = True
        for local_path, remote_name, content_type in files_to_sync:
            ok = upload_file(local_path, remote_name, content_type=content_type)
            if not ok:
                all_ok = False

        if all_ok:
            print(f"[{timestamp}] ✓ Sincronização com Supabase concluída com sucesso.")
        else:
            print(f"[{timestamp}] ⚠ Sincronização com Supabase finalizada com alertas.")
        return all_ok
    except Exception as e:
        print(f"[{timestamp}] ✗ Falha na sincronização com Supabase: {e}")
        return False


if __name__ == "__main__":
    if sys.stdout and hasattr(sys.stdout, "reconfigure") and sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ok = sync_all_data()
    sys.exit(0 if ok else 1)
