"""
mapped_column()
This defines the actual database column and its constraints.

id: Mapped[int]
This is Python's type annotation, telling SQLAlchemy what type of Python value this column represents.

mapped_column()
This defines the actual database column and its constraints.

primary_key=True
postgres will treat id as primary key

unique=True
no duplicates in the houseeee babyyyy(column)

default="active"
This is a Python-side default. When SQLAlchemy inserts a User without specifying status, it supplies "active".
It does not mean every possible database insertion automatically gets this default. We'll consider a server-side default when finalizing the schema.


server_default=text("'active'")
Previously, we had Python-side defaults. Now we've also added database-side defaults.
default="active"  : This is applied by SQLAlchemy when inserting a record.
server_default=text("'active'")   :   This is applied by PostgreSQL itself when an insert doesn't provide a value.
Why both? Because records might eventually be inserted through different database clients, not just our FastAPI application.

What are CheckConstraints?
E.G. account_status = 'sleeping'
That's not a valid status.
Our database should reject it, even if someone bypasses our API.


"""

from sqlalchemy import (
    String, 
    Integer, 
    CheckConstraint, 
    text
)

from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class User(Base):
    __tablename__ = "users"


# DATABASE CONSTRAINTS
    __table_args__=(

        CheckConstraint(
            "account_status IN ('active' , 'inactive')",
            name = "check_account_status"
        ),

        CheckConstraint(
            "unstop_status IN ('active' , 'inactive' , 'UNKNOWN')",
            name = "check_unstop_status"
        ),
    )

    # PRIMARY KEY
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key= True
    )

    #unstop info
    unstop_username: Mapped[str|None] = mapped_column(
        String(100),
        unique=True,
        nullable=True
    )

    unstop_email: Mapped[str|None] = mapped_column(
        String(255),
        unique = True,
        nullable = True
    )

    phone_number: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    college_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

# ACCOUNT STATUS - decided by prabhleen (bcoz arnav is CONFUSED!!!!)
    # CATALYST ACC STATUS

    account_status: Mapped[str] = mapped_column(
        String(20),
        nullable= False,
        default= "active",
        server_default = text("'active'")
    )

    #UNSTOP ACC STATUS
    unstop_status: Mapped[str] = mapped_column(
        String(20),
        nullable= False,
        default= "UNKNOWN",
        server_default = text("'UNKNOWN'")

    )

