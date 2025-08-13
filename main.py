# from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi import FastAPI, Depends, HTTPException, Security, Query, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlmodel import SQLModel, create_engine, Session, select
from models.user import User, UserCreate, UserLogin
from models.apikey import ApiKey
from models.orders import Order, OrderCreate, OrderUpdate, OrderStatus
import secrets
from models.product import Product, ProductCreate, ProductUpdate
from fastapi.openapi.utils import get_openapi
import os
from dotenv import load_dotenv
import hmac
import hashlib

app = FastAPI()

# Load variables from .env file
load_dotenv()

# Now use env variables
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
DATABASE_URL = os.getenv("DATABASE_URL")

if not WEBHOOK_SECRET or not DATABASE_URL:
    raise RuntimeError("Missing required environment variables")

engine = create_engine(DATABASE_URL, echo=True)  
@app.on_event("startup")
def on_startup():
    SQLModel.metadata.create_all(engine) 

@app.get("/")
def read_root():
    return {"message": "Welcome to the Product and Order API! Please register or login get your api key then authorize and use the apis"}

@app.post("/createUser")
def create_user(user: UserCreate):
    user_db = User.from_orm(user)
    with Session(engine) as session:
        existing_user = session.exec(select(User).where(User.email == user.email)).first()
        if existing_user:
            raise HTTPException(status_code=400, detail="Email already registered")
        session.add(user_db)
        session.commit()
        session.refresh(user_db)
    return user_db

@app.post("/login")
def user_login(user: UserLogin):
    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.email == user.email)).first()
        if not db_user or db_user.password != user.password:
            raise HTTPException(status_code=400, detail="Invalid credentials")
    return {"message": "Login successful", "user_id": db_user.id}

@app.get("/createApiKey")
def create_api_key(user_id: int):
    with Session(engine) as session:
        user = session.exec(select(User).where(User.id == user_id)).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        api_key = ApiKey(key=generateApiKey(), user_id=user_id)
        session.add(api_key)
        session.commit()
        session.refresh(api_key)
        return {"message": "ApiKey created successfully", "apikey": api_key.key}

def generateApiKey():
    return secrets.token_hex(16)

@app.get("/getApiKeys")
def get_api_keys(user_id: int):
    with Session(engine) as session:
        user = session.exec(select(User).where(User.id == user_id)).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        api_keys = session.exec(select(ApiKey).where(ApiKey.user_id == user_id)).all()
        return api_keys

# def verify_api_key(x_api_key: str = Header(...)):
#     with Session(engine) as session:
#         statement = select(APIKey).where(APIKey.apikey == x_api_key)
#         key = session.exec(statement).first()
#         if not key:
#             raise HTTPException(status_code=401, detail="Invalid API key")
#         return key  # You can return key or user info if needed

security = HTTPBearer()

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(title="My API", version="1.0.0", routes=app.routes)
    openapi_schema["components"]["securitySchemes"] = {
        "HTTPBearer": {"type": "http", "scheme": "bearer"}
    }
    # Add security only to routes that have `verify_api_key` dependency
    for path in openapi_schema["paths"].values():
        for operation in path.values():
            # Check if operation has "security" key (FastAPI adds this automatically for Security dependencies)
            if "security" in operation:
                continue
    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi

def verify_api_key(
    credentials: HTTPAuthorizationCredentials = Security(security),
) -> ApiKey:
    token = credentials.credentials  # Extract token after 'Bearer '

    with Session(engine) as session:
        statement = select(ApiKey).where(ApiKey.key == token)
        key = session.exec(statement).first()
        if not key:
            raise HTTPException(status_code=401, detail="Invalid API key")
        return key


@app.post("/createproduct", response_model=Product)
def create_product(
    product_in: ProductCreate,
    api_key: ApiKey = Depends(verify_api_key)  # Require valid API key here
):
    with Session(engine) as session:
        # Check if SKU exists already
        existing = session.exec(select(Product).where(Product.sku == product_in.sku)).first()
        if existing:
            raise HTTPException(status_code=400, detail="SKU already exists")

        product = Product.from_orm(product_in)
        session.add(product)
        session.commit()
        session.refresh(product)
        return product

@app.get("/products", response_model=list[Product])
def get_products(
    limit: int = Query(10, gt=0, le=100), offset: int = Query(0, ge=0),
    api_key: ApiKey = Depends(verify_api_key)  # Require valid API key here
):
    with Session(engine) as session:
        statement = select(Product).offset(offset).limit(limit)
        products = session.exec(statement).all()
        return products

@app.get("/product/{product_id}", response_model=Product)
def get_product_with_id(
    product_id: int,
    api_key: ApiKey = Depends(verify_api_key)  # Require valid API key here
):
    with Session(engine) as session:
        product = session.exec(select(Product).where(Product.id == product_id)).first()
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        return product

@app.put("/product/{product_id}", response_model=Product)
def update_product(product_id:int,product: ProductUpdate,
api_key: ApiKey = Depends(verify_api_key) ) :
    with Session(engine) as session:
        db_product = session.exec(select(Product).where(Product.id == product_id)).first()
        if not db_product:
            raise HTTPException(status_code=404, detail="Product not found")

        # Update fields if provided
        if product.sku is not None:
            db_product.sku = product.sku
        if product.name is not None:
            db_product.name = product.name
        if product.price is not None:
            db_product.price = product.price
        if product.stock is not None:
            db_product.stock = product.stock

        session.add(db_product)
        session.commit()
        session.refresh(db_product)
        return db_product

@app.delete("/product/{product_id}")
def delete_product(product_id: int,
    api_key: ApiKey = Depends(verify_api_key)):
    with Session(engine) as session:
        db_product = session.exec(select(Product).where(Product.id == product_id)).first()
        if not db_product:
            raise HTTPException(status_code=404, detail="Product not found")

        session.delete(db_product)
        session.commit()
        return {"message": "Product deleted successfully"}
    

# Create order
@app.post("/createorder", response_model=Order)
def create_order(
    order_in: OrderCreate,
    api_key: ApiKey = Depends(verify_api_key)
):
    with Session(engine) as session:
        # 1. Check if product exists
        product = session.get(Product, order_in.product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")

        # 2. Check stock availability
        if product.quantity < order_in.quantity:
            raise HTTPException(status_code=400, detail="Not enough stock available")

        # 3. Reduce product stock
        product.quantity -= order_in.quantity
        session.add(product)  # Mark product as updated

        # 4. Create the order
        order = Order(
            product_id=order_in.product_id,
            quantity=order_in.quantity,
            status=OrderStatus.pending,
        )
        session.add(order)

        # 5. Commit changes together (atomic transaction)
        session.commit()
        session.refresh(order)

        return order


# Update order
@app.put("/orders/{order_id}", response_model=Order)
def update_order(
    order_id: int,
    order_in: OrderUpdate,
    api_key: ApiKey = Depends(verify_api_key),
):
    with Session(engine) as session:
        order = session.get(Order, order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
            #raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

        update_data = order_in.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(order, key, value)

        session.add(order)
        session.commit()
        session.refresh(order)
        return order

# Delete order
@app.delete("/orders/{order_id}", response_model=dict)
def delete_order(order_id: int, api_key: ApiKey = Depends(verify_api_key)):
    with Session(engine) as session:
        order = session.get(Order, order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        session.delete(order)
        session.commit()
        return {"msg": "Order deleted successfully"}


# To prevent replay attacks
PROCESSED_EVENTS = set()

@app.post("/webhooks/payment")
async def payment_webhook(
    request: Request,
    x_payment_signature: str = Header(...),
    x_payment_timestamp: int = Header(...),
    x_payment_event_id: str = Header(...)
):
    # 1. Read raw body exactly as received
    body_bytes = await request.body()

    # 2. Check replay (older than 5 min)
    now = int(time.time())
    if abs(now - x_payment_timestamp) > 300:
        raise HTTPException(status_code=400, detail="Event too old")

    # 3. Prevent processing same event twice
    if x_payment_event_id in PROCESSED_EVENTS:
        raise HTTPException(status_code=409, detail="Duplicate event")
    PROCESSED_EVENTS.add(x_payment_event_id)

    # 4. Verify signature
    payload_to_sign = f"{x_payment_timestamp}.{body_bytes.decode()}".encode()
    computed_sig = hmac.new(
        WEBHOOK_SECRET.encode(),
        payload_to_sign,
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(computed_sig, x_payment_signature):
        raise HTTPException(status_code=401, detail="Invalid signature")

    # 5. Parse body
    data = await request.json()
    event_type = data.get("type")
    order_id = data.get("order_id")

    # 6. Process event
    if event_type == "payment.succeeded":
        with Session(engine) as session:
            order = session.exec(select(Order).where(Order.id == order_id)).first()
            if not order:
                raise HTTPException(status_code=404, detail="Order not found")
            order.status = OrderStatus.paid
            session.add(order)
            session.commit()
            session.refresh(order)
        return {"message": f"Order {order_id} marked as paid"}

    return {"message": "Event ignored"}