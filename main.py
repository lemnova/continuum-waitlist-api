import time
import os
import httpx
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from pydantic import BaseModel, EmailStr
from colorama import Fore, Style, init

# Inicializa o colorama para resetar a cor automaticamente após cada print
init(autoreset=True)

# Carrega variáveis do arquivo .env
load_dotenv()

app = FastAPI(title="Waitlist Continuum API")

# 🔐 Configurações via ENV
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
RATE_LIMIT = int(os.getenv("RATE_LIMIT", 100))
RATE_WINDOW = int(os.getenv("RATE_WINDOW", 900))
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "").split(",")

# 🌐 Configuração de CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["POST"],
    allow_headers=["*"],
)

# 📋 Schema de Validação (Pydantic)
class WaitlistEntry(BaseModel):
    email: EmailStr

# 🚧 Armazenamento do Rate Limit (Em memória)
requests_log = {}

def check_rate_limit(ip: str):
    now = time.time()
    window_start = now - RATE_WINDOW
    
    if ip not in requests_log:
        requests_log[ip] = []
    
    # Limpa logs antigos
    requests_log[ip] = [t for t in requests_log[ip] if t > window_start]
    
    if len(requests_log[ip]) >= RATE_LIMIT:
        print(f"{Fore.RED}[!] Rate limit atingido por: {ip}")
        raise HTTPException(status_code=429, detail="Muitas solicitações. Tente mais tarde.")
    
    requests_log[ip].append(now)

# 🚀 Evento de inicialização com estilo
@app.on_event("startup")
async def startup_event():
    print(f"\n{Fore.CYAN}{'='*40}")
    print(f"{Fore.GREEN}{Style.BRIGHT}CONTINUUM WAITLIST API")
    print(f"{Fore.YELLOW}Status: {Fore.WHITE}Online")
    print(f"{Fore.YELLOW}Origins: {Fore.WHITE}{ALLOWED_ORIGINS}")
    print(f"{Fore.CYAN}{'='*40}\n")

# 🏁 Endpoint Principal
@app.post("/waitlist")
async def join_waitlist(data: WaitlistEntry, request: Request):
    ip = request.client.host
    check_rate_limit(ip)
    
    email_clean = data.email.lower().strip()
    
    print(f"{Fore.BLUE}[INFO]{Fore.WHITE} Tentativa de cadastro: {email_clean} (IP: {ip})")

    async with httpx.AsyncClient() as client:
        try:
            res = await client.post(
                f"{SUPABASE_URL}/rest/v1/waitlist",
                headers={
                    "apikey": SUPABASE_KEY,
                    "Authorization": f"Bearer {SUPABASE_KEY}",
                    "Content-Type": "application/json",
                    "Prefer": "return=minimal"
                },
                json={"email": email_clean}
            )
            
            if res.status_code == 201:
                print(f"{Fore.GREEN}[SUCCESS]{Fore.WHITE} {email_clean} adicionado à lista!")
                return {"success": True}
            
            if res.status_code == 409:
                print(f"{Fore.YELLOW}[WARN]{Fore.WHITE} E-mail duplicado: {email_clean}")
                return JSONResponse(
                    status_code=400, 
                    content={"error": "E-mail já cadastrado"}
                )

            print(f"{Fore.RED}[ERROR]{Fore.WHITE} Supabase retornou status: {res.status_code}")
            raise HTTPException(status_code=500, detail="Erro ao salvar no banco de dados")

        except httpx.RequestError as exc:
            print(f"{Fore.RED}[CRITICAL]{Fore.WHITE} Erro de conexão: {exc}")
            raise HTTPException(status_code=503, detail="Serviço de banco de dados indisponível")
