import os
from flask import Flask, jsonify, request
from flask_cors import CORS
import psycopg2
import hashlib
import json

app = Flask(__name__)
CORS(app)

# Veritabanı bağlantısı
DB_URL = os.environ.get('DATABASE_URL')

# -----------------------------------------
# YARDIMCI FONKSİYONLAR
# -----------------------------------------

def admin_mi(kullanici_adi):
    """Kullanıcının admin olup olmadığını kontrol eder"""
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    cur.execute('SELECT admin FROM players WHERE kullanici_adi = %s', (kullanici_adi,))
    sonuc = cur.fetchone()
    cur.close()
    conn.close()
    return sonuc and sonuc[0] == True

def sifrele(sifre):
    """Şifreyi SHA256 ile şifreler"""
    return hashlib.sha256(sifre.encode()).hexdigest()

# -----------------------------------------
# GİRİŞ / KAYIT İŞLEMLERİ
# -----------------------------------------

@app.route('/healthz')
def health():
    return 'OK', 200

@app.route('/api/kayit', methods=['POST'])
def kayit():
    """Yeni oyuncu kaydı"""
    data = request.json
    kullanici = data['kullanici_adi']
    sifre = data['sifre']
    
    sifrelenmis = sifrele(sifre)
    
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    
    try:
        cur.execute(
            'INSERT INTO players (kullanici_adi, sifre) VALUES (%s, %s)',
            (kullanici, sifrelenmis)
        )
        conn.commit()
        return jsonify({'basarili': True, 'mesaj': 'Kayıt başarılı!'})
    except:
        return jsonify({'basarili': False, 'mesaj': 'Bu kullanıcı adı zaten var!'})
    finally:
        cur.close()
        conn.close()
@app.route('/api/kayit', methods=['POST'])
def kayit():
    data = request.json
    kullanici = data['kullanici_adi']
    email = data.get('email', '')
    sifre = data['sifre']
    
    sifrelenmis = sifrele(sifre)
    
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    
    try:
        cur.execute(
            'INSERT INTO players (kullanici_adi, email, sifre) VALUES (%s, %s, %s)',
            (kullanici, email, sifrelenmis)
        )
        conn.commit()
        return jsonify({'basarili': True, 'mesaj': 'Kayıt başarılı!'})
    except Exception as e:
        if 'duplicate key' in str(e):
            if 'kullanici_adi' in str(e):
                return jsonify({'basarili': False, 'mesaj': 'Bu kullanıcı adı zaten var!'})
            elif 'email' in str(e):
                return jsonify({'basarili': False, 'mesaj': 'Bu email zaten kayıtlı!'})
        return jsonify({'basarili': False, 'mesaj': 'Bir hata oluştu!'})
    finally:
        cur.close()
        conn.close()
    
    if oyuncu:
        if oyuncu[3]:  # bloklandi kontrolü
            return jsonify({'basarili': False, 'mesaj': 'Bu hesap bloklanmış!'})
        
        return jsonify({
            'basarili': True,
            'kullanici': kullanici,
            'coin': oyuncu[1],
            'admin': oyuncu[2]
        })
    else:
        return jsonify({'basarili': False, 'mesaj': 'Hatalı giriş!'})

# -----------------------------------------
# ADMIN İŞLEMLERİ
# -----------------------------------------

@app.route('/api/admin/bakiye', methods=['POST'])
def admin_bakiye():
    """Admin bakiye ekleme/çıkarma"""
    data = request.json
    admin_adi = data['admin_adi']
    hedef_kullanici = data['kullanici']
    miktar = data['miktar']
    islem = data['islem']
    neden = data['neden']
    
    # Admin mi kontrol et
    if not admin_mi(admin_adi):
        return jsonify({'basarili': False, 'mesaj': 'Yetkiniz yok!'})
    
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    
    # Hedef oyuncuyu bul
    cur.execute('SELECT id, coin FROM players WHERE kullanici_adi = %s', (hedef_kullanici,))
    oyuncu = cur.fetchone()
    
    if not oyuncu:
        return jsonify({'basarili': False, 'mesaj': 'Oyuncu bulunamadı!'})
    
    oyuncu_id, mevcut_coin = oyuncu
    
    # Coin güncelle
    if islem == 'ekle':
        yeni_coin = mevcut_coin + miktar
        mesaj = f'{miktar} coin eklendi'
    else:
        yeni_coin = max(0, mevcut_coin - miktar)
        mesaj = f'{miktar} coin çıkarıldı'
    
    cur.execute(
        'UPDATE players SET coin = %s WHERE id = %s',
        (yeni_coin, oyuncu_id)
    )
    
    # İşlemi kaydet
    cur.execute(
        '''INSERT INTO coin_islemleri 
           (oyuncu_id, admin_id, miktar, islem_tipi, nedeni)
           VALUES (%s, (SELECT id FROM players WHERE kullanici_adi = %s), %s, %s, %s)''',
        (oyuncu_id, admin_adi, miktar, islem, neden)
    )
    
    conn.commit()
    cur.close()
    conn.close()
    
    return jsonify({
        'basarili': True,
        'mesaj': mesaj,
        'yeni_coin': yeni_coin
    })

@app.route('/api/admin/blokla', methods=['POST'])
def admin_blokla():
    """Oyuncu bloklama"""
    data = request.json
    admin_adi = data['admin_adi']
    hedef_kullanici = data['kullanici']
    neden = data['neden']
    
    if not admin_mi(admin_adi):
        return jsonify({'basarili': False, 'mesaj': 'Yetkiniz yok!'})
    
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    
    # Hedef oyuncuyu bul
    cur.execute('SELECT id, ip_adresi FROM players WHERE kullanici_adi = %s', (hedef_kullanici,))
    oyuncu = cur.fetchone()
    
    if not oyuncu:
        return jsonify({'basarili': False, 'mesaj': 'Oyuncu bulunamadı!'})
    
    oyuncu_id, ip = oyuncu
    
    # Oyuncuyu blokla
    cur.execute(
        'UPDATE players SET bloklandi = TRUE, blok_nedeni = %s WHERE id = %s',
        (neden, oyuncu_id)
    )
    
    # IP'yi bloklananlar listesine ekle
    if ip:
        cur.execute(
            '''INSERT INTO bloklanan_ipler (ip_adresi, nedeni, admin_id)
               VALUES (%s, %s, (SELECT id FROM players WHERE kullanici_adi = %s))''',
            (ip, neden, admin_adi)
        )
    
    conn.commit()
    cur.close()
    conn.close()
    
    return jsonify({'basarili': True, 'mesaj': f'{hedef_kullanici} bloklandı!'})

@app.route('/api/admin/oyuncular', methods=['GET'])
def admin_oyuncular():
    """Tüm oyuncuları listele (admin için)"""
    admin_adi = request.args.get('admin')
    
    if not admin_mi(admin_adi):
        return jsonify({'basarili': False, 'mesaj': 'Yetkiniz yok!'})
    
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    
    cur.execute('''
        SELECT id, kullanici_adi, coin, toplam_oyun, kazanma_sayisi, 
               admin, bloklandi, kayit_tarihi 
        FROM players ORDER BY id
    ''')
    oyuncular = cur.fetchall()
    
    sonuc = []
    for o in oyuncular:
        sonuc.append({
            'id': o[0],
            'kullanici': o[1],
            'coin': o[2],
            'toplam_oyun': o[3],
            'kazanma': o[4],
            'admin': o[5],
            'bloklandi': o[6],
            'kayit_tarihi': o[7]
        })
    
    cur.close()
    conn.close()
    
    return jsonify(sonuc)

# -----------------------------------------
# OYUN İŞLEMLERİ (başlangıç - doldurulacak)
# -----------------------------------------

@app.route('/api/oyun/oda_ac', methods=['POST'])
def oda_ac():
    """Yeni oda aç"""
    # Bu kısmı daha sonra doldurucaz
    return jsonify({'mesaj': 'henüz yapılmadı'})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 10000))

    app.run(host='0.0.0.0', port=port)
