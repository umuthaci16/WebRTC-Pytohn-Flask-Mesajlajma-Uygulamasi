from datetime import datetime
from flask import flash
from pymongo import MongoClient #veritabanı bağlantısı için import
from werkzeug.security import generate_password_hash # şifre hashleme için import
from pymongo.server_api import ServerApi
from user import User



client=MongoClient("mongodb+srv://umut:123Umut123@umutdb.eomim.mongodb.net/?retryWrites=true&w=majority&appName=umutdb")
chat_db=client.get_database("ChatDB") # veritabanı bağlantısı
users_collection=chat_db.get_collection("users") # users collections bağlantı
mesajlar_collection=chat_db.get_collection("mesajlar")
rooms_collection=chat_db.get_collection("rooms")


def delete_message_from_db(messageID):
    mesajlar_collection.delete_one({'_id':messageID})


def get_message_by_ID(messageID):
    return mesajlar_collection.find({'_id':messageID})

def save_message_get_id(mesaj,sender,receiver,room):
   result= mesajlar_collection.insert_one({'text':mesaj,'sender':sender,'receiver':receiver,'room':room,'timestamp':datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
   return result.inserted_id 
def select_message(text,sender,receiver,room):
    return mesajlar_collection.find({'text':text,'sender':text,'receiver':receiver,'room':room})

def get_messages(room):
    messages=mesajlar_collection.find({'room':room})
    return messages

def update_message(messageID, text):
    mesajlar_collection.update_one({'_id': messageID}, {'$set': {'text': text}})

def save_room(room):
    if rooms_collection.find_one({'room':room})==None:
        rooms_collection.insert_one({'room':room})
        


def save_user(username,email,password): # kullanıcı kaydetme
      password_hash=generate_password_hash(password)
      users_collection.insert_one({'_id': username, 'email':email,'password':password_hash})


def check_exists(username,email):
    exist=False
    existing_email = users_collection.find_one({'email': email}) 
    existing_user= users_collection.find_one({"_id": username})
    if existing_email !=None or existing_user!=None:
        exist=True
    
    return exist
    

def get_user(username):
  user_data= users_collection.find_one({"_id": username})

  if user_data!=None:
   return User(user_data["_id"],user_data["email"],user_data["password"])
   
  else:
     return None



