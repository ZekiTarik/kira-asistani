from fastapi import FastAPI

# Uygulamamızı oluşturuyoruz. title, otomatik dokümantasyon sayfasında görünecek.
app = FastAPI(title="Kira Asistanı API")


# "/health" adresine GET isteği gelince bu fonksiyon çalışır.
# Sunucunun ayakta olup olmadığını kontrol etmek için kullanılır.
@app.get("/health")
def health():
    return {"durum": "çalışıyor"}