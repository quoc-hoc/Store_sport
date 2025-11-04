# Initialize database with sample products
from server_flask import db, Product, User
# recreate DB
db.drop_all()
db.create_all()
# sample products (images point to static/svg placeholders)
products = [
    {'name': 'Huy Chương Bóng Đá', 'price': 15000, 'old_price': 25000, 'image': 'demo-medal.svg', 'stock': 20},
    {'name': 'Tất Chống Trơn Dài', 'price': 35000, 'old_price': 59000, 'image': 'demo-sock.svg', 'stock': 50},
    {'name': 'Vớ Thể Thao', 'price': 16000, 'old_price': 30000, 'image': 'demo-sleeve.svg', 'stock': 60},
    {'name': 'Băng Keo Vải', 'price': 45000, 'old_price': 66000, 'image': 'demo-tape.svg', 'stock': 30},
    {'name': 'Balo Thể Thao', 'price': 159000, 'old_price': 219000, 'image': 'demo-bag.svg', 'stock': 15},
    {'name': 'Giày Bóng Đá', 'price': 450000, 'old_price': 750000, 'image': 'demo-shoe.svg', 'stock': 10}
]
for p in products:
    prod = Product(name=p['name'], price=p['price'], old_price=p.get('old_price'), image=p['image'], stock=p.get('stock',0))
    db.session.add(prod)
# add demo user: user/password
db.session.add(User(username='user', password='password'))
db.session.commit()
print('Initialized DB with sample products and user (user/password)')
