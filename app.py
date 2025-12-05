from functools import wraps
from bson import ObjectId # type: ignore
from flask import Flask, flash, render_template, request, redirect, session, url_for, make_response # type: ignore
from flask_socketio import SocketIO, emit, join_room, disconnect # type: ignore
from pymongo import MongoClient # type: ignore
import socketio # type: ignore
from db import delete_message_from_db, get_message_by_ID, get_messages, get_user, save_message_get_id, save_user, check_exists,save_room, select_message, update_message
import jwt # type: ignore
from datetime import datetime, timedelta

from user import User


app = Flask(__name__)

app.secret_key = "JWT_SECRET_KEY"  # Secret key JWT girişi

socketio = SocketIO(app)

app.config['JWT_SECRET_KEY'] = "JWT_SECRET_KEY"  # Secret key

client=MongoClient("mongodb://localhost:27017/") # MongoDB bağlantısı
chat_db=client.get_database("ChatDB") # veritabanı bağlantısı
users_collection=chat_db.get_collection("users") # users collections bağlantı

active_users = set()

def generate_jwt(user): # jwt oluşturur
    payload = {
        'username': user.username,
        'exp': datetime.utcnow() + timedelta(minutes=10)  # Süre boyunca token geçerli olur
    }
    token = jwt.encode(payload, app.config['JWT_SECRET_KEY'], algorithm='HS256')
    return token

def jwt_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.cookies.get('jwt')
        if not token:
            return redirect(url_for('giris'))  # Token yoksa girişe yönlendir

        try:
            payload = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithms=['HS256'])
            request.user = get_user(payload['username'])  # Kullanıcıyı payload dan yükleme
            if not request.user:
                return redirect(url_for('giris'))
        except jwt.ExpiredSignatureError:
            return redirect(url_for('giris'))  # Eğer tokenin süresi geçtiyse girişe yönlendir
        except jwt.InvalidTokenError:
            return redirect(url_for('giris'))  # Eğer tokenin geçerli değilse girişe yönlendir

        return f(*args, **kwargs)
    return decorated

@app.route('/')
def yonlendir():
    return redirect(url_for('giris'))

@app.route('/giris', methods=['GET', 'POST'])
def giris():
    if request.method == 'POST':
        username = request.form.get("username")
        password_input = request.form.get("password")
        user = get_user(username)

        if user and user.check_password(password_input):
            token = generate_jwt(user)  # JWT oluştur

            session['username'] = username 
            active_users.add(username)  # Add user to active users set
            
            print("JWT Token:", token) 

            response = make_response(redirect(url_for("home")))
            response.set_cookie('jwt', token, httponly=True)  # JWT'yi cookieda sakla
            return response
        else:
            mesage = "Giriş yapılamadı"
            return render_template("giris.html", message=mesage)
    
    return render_template("giris.html")

@app.route("/cikis")
def logout():
    username = session.pop('username', None)
    if username:
        active_users.discard(username)  # Remove user from active users set
    response = make_response(redirect(url_for("giris")))
    response.delete_cookie('jwt')  # JWT cookieyi sil
    print("JWT cookie silindi")
   
   
    return response

@app.route('/kayit', methods=["GET", "POST"])
def kayit():
   
    if request.method == 'POST':
        username = request.form.get("username")
        password_input = request.form.get("password")
        password_repeat = request.form.get("confirmPassword")
        email = request.form.get('email')

        if password_input == password_repeat:
            if check_exists(username, email):
                print("Zaten bu bilgilerle birisi kaydolmuş.")
                flash('Zaten bu bilgilerle birisi kaydolmuş.')
                return redirect("kayit")
            save_user(username, email, password_input)
            print("Kayıt başarılı")
          
            return redirect(url_for("giris"))
        else:
            print("Şifreler uyuşmuyor, lütfen tekrar deneyin.")
            flash('Şifreler uyuşmuyor, lütfen tekrar deneyin.')
            return redirect("kayit")

    return render_template("kayit.html")

@app.route("/anasayfa", methods=["GET", "POST"])
@jwt_required  # Anasayfaya sadece tokene sahip olanlar girebilir
def home():
    username = session.get('username')
    msg="Hoş geldin "+username
    
    
    kullanicilar =list(users_collection.find({}, {"_id": 1}))
    

    for kullanici in kullanicilar:
        
        if(kullanici['_id']==username):
            kullanicilar.remove(kullanici)
         

    return render_template("anasayfa.html",message=msg,users=kullanicilar,user_name=username, active_users=active_users)


@app.route('/user/<user_id>')
@jwt_required 
def user_chat(user_id,searched_messages=None):
    sender=session.get('username')
    receiver=user_id
    
    room = f"{min(sender, receiver)}-{max(receiver, sender)}"
    save_room(room)

    old_messages = list(get_messages(room))
    username = session.get('username')
    kullanicilar =list(users_collection.find({}, {"_id": 1}))

    for kullanici in kullanicilar:
        
        if(kullanici['_id']==username):
            kullanicilar.remove(kullanici)

    if searched_messages!=None:
        old_messages=searched_messages
             
    return render_template('chat.html', room=room, user1_id=sender, user2_id=receiver, messages=old_messages,users=kullanicilar,user_name=sender, active_users=active_users)


@socketio.on('join_room')
def on_join(data):
    room = data['room']
    join_room(room)

    

    emit('user_joined', {"room": room}, room=room)

    
def convert_objectid_to_str(data):
    if isinstance(data, list):
        for item in data:
            if '_id' in item:
                item['_id'] = str(item['_id'])
    elif isinstance(data, dict):
        if '_id' in data:
            data['_id'] = str(data['_id'])
    return data

@socketio.on('send_message')
def handle_message(data):
    room = data['room']
    message_text = data['message']
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    messageID=data['messageID']
   

    
    object_id=save_message_get_id(message_text,data['sender'],data['receiver'],room)  
    object_id_str = str(object_id)  # Convert ObjectId to string
    
    
    
    
    
   
     

    # Mesajı odaya yayınla
    emit('receive_message', {
        "text": message_text,
        "timestamp": timestamp,
        "sender": data['sender'],
        "messageID": object_id_str  # Use the string version of ObjectId
    }, room=room)

@app.route('/search-message/<room>/<receiver>', methods=['GET', 'POST'])
def search_message(room, receiver):
    search_input = None
    username = session.get("username")
    
    if request.method == 'GET':
        search_input = request.args.get('searchInput').strip()
    elif request.method == 'POST':
        search_input = request.form.get('searchInput').strip()

    searched_messages = list(get_messages(room))
    
    # Check the type of message['text'] before decoding
    def get_message_text(message):
        text = message['text']
        return text.decode('utf-8') if isinstance(text, bytes) else text

    searched_messages = [message for message in searched_messages if search_input.lower().strip() in get_message_text(message).lower().strip()]
    
    kullanicilar = list(users_collection.find({}, {"_id": 1}))

    for kullanici in kullanicilar:
        if kullanici['_id'] == username:
            kullanicilar.remove(kullanici)

    return render_template('chat.html', room=room, user1_id=username, user2_id=receiver, messages=searched_messages, users=kullanicilar, user_name=username)

@app.route('/delete_message/<message_id>', methods=['POST'])
def delete_message(message_id):
   
    username=session.get('username')

    object_id = ObjectId(message_id)
    
    message=get_message_by_ID(object_id)
    first_message = next(message, None)  # İlk belgeyi al, yoksa None döner
    
    sender=None

    if first_message:  # Eğer belge varsa
     sender = first_message.get('sender')  # 'sender' alanını al
     
    else:
     print("Mesaj bulunamadı.")
    

    # kullanıcının silmek istediği mesaj kendisine ait mi onu kontrol ediyoruz
    if sender==username:
        delete_message_from_db(object_id)
    else:
        print('mesajı silmeniz için yetki yok')
        flash('Mesajı silmeniz için yetkiniz yok')

    return redirect(request.referrer)

@app.route('/edit_message/<message_id>', methods=['POST'])
def edit_message(message_id):
   
    username = session.get('username')
    new_message_text = request.form.get('new_message')

    object_id = ObjectId(message_id)
    message = get_message_by_ID(object_id)
    first_message = next(message, None)  # İlk belgeyi al, yoksa None döner

    sender = None
    if first_message:  # Eğer belge varsa
        sender = first_message.get('sender')  # 'sender' alanını al
    else:
        flash('Mesaj bulunamadı')

    # kullanıcının düzenlemek istediği mesaj kendisine ait mi onu kontrol ediyoruz
    if sender == username:
        # Mesajı güncelle
        update_message(object_id,new_message_text)
    else:
        print('Mesajı düzenlemek için yetki yok')
        flash('Mesajı düzenlemek için yetkiniz yok')

    return redirect(request.referrer)


    
         



if __name__ == '__main__':
   socketio.run(app,host='0.0.0.0',port=5000 ,  debug=True)
