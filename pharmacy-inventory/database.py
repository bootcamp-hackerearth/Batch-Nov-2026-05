
from sqlalchemy import create_engine, URL
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = URL.create(
    drivername="mysql+pymysql",
    username="root",
    password="pranesh@123",
    host="localhost",
    port=3306,
    database="pharmacy_inventory"
)

engine = create_engine(
    DATABASE_URL,
    echo=True
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)

Base = declarative_base()

from sqlalchemy import text

with SessionLocal() as session:
    result = session.execute(
        text("SELECT DATABASE(), @@hostname, @@port")
    )
    print("PYTHON DATABASE:", result.fetchone())
from sqlalchemy import text

with SessionLocal() as session:
    result = session.execute(text("""
        SELECT
            DATABASE(),
            @@hostname,
            @@port,
            @@server_uuid,
            @@server_id
    """))
    print("PYTHON SERVER:", result.fetchone())

    result = session.execute(text("""
        SELECT * FROM products
        WHERE product_id = 'TEST002'
    """))
    print("PYTHON PRODUCT:", result.fetchone())