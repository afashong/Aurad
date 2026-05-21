#!/usr/bin/env python3
"""
Database Initialization Script for AURA
Creates all tables and optionally seeds with sample data
"""
import sys
import os
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.app import create_app
from src.models import db, User, Audit, Report


def init_database(drop_existing=False, seed_data=False):
    """
    Initialize the database schema

    Args:
        drop_existing: If True, drops all existing tables first (DESTRUCTIVE!)
        seed_data: If True, populates database with sample data
    """
    app = create_app()

    with app.app_context():
        print("** Initializing AURA Database...")

        if drop_existing:
            print("!  WARNING: Dropping all existing tables...")
            response = input("Are you sure? This will DELETE ALL DATA! (yes/no): ")
            if response.lower() != 'yes':
                print("X Aborted.")
                return
            db.drop_all()
            print("OK Dropped all tables")

        # Create all tables
        print("-- Creating database tables...")
        db.create_all()
        print("OK Database schema created successfully")

        # Verify tables were created
        inspector = db.inspect(db.engine)
        tables = inspector.get_table_names()
        print(f"-- Created tables: {', '.join(tables)}")

        if seed_data:
            print("\n-- Seeding sample data...")
            seed_sample_data()
            print("OK Sample data seeded successfully")

        print("\n✨ Database initialization complete!")


def seed_sample_data():
    """Seed the database with sample data for development/testing"""

    # Check if data already exists
    if User.query.first():
        print("!  Database already contains data. Skipping seed.")
        return

    print("Creating sample users...")

    # Sample users (passwords will be hashed by the User model)
    sample_users = [
        {
            'username': 'samuel.acheampong',
            'email': 'samuel.acheampong@ecobank.com',
            'first_name': 'Samuel',
            'last_name': 'Acheampong',
            'role': 'super_admin',
            'department': 'Internal Audit',
            'is_active': True
        },
        {
            'username': 'ghana.kwame',
            'email': 'ghana.kwame@ecobank.com',
            'first_name': 'Ghana',
            'last_name': 'Kwame',
            'role': 'audit_head',
            'department': 'Internal Audit',
            'is_active': True
        },
        {
            'username': 'michael.yorke',
            'email': 'michael.yorke@ecobank.com',
            'first_name': 'Michael',
            'last_name': 'Yorke',
            'role': 'auditor',
            'department': 'Internal Audit',
            'is_active': True
        },
        {
            'username': 'madi.emmanuel',
            'email': 'madi.emmanuel@ecobank.com',
            'first_name': 'Madi',
            'last_name': 'Emmanuel',
            'role': 'auditor',
            'department': 'Internal Audit',
            'is_active': True
        },
        {
            'username': 'ebenezer.kwaa',
            'email': 'ebenezer.kwaa@ecobank.com',
            'first_name': 'Ebenezer',
            'last_name': 'Kwaa',
            'role': 'auditor',
            'department': 'Internal Audit',
            'is_active': True
        }
    ]

    users_created = []
    for user_data in sample_users:
        user = User(**user_data)
        user.has_completed_onboarding = True
        db.session.add(user)
        users_created.append(user)

    db.session.commit()
    print(f"OK Created {len(users_created)} sample users")

    # Create sample audits
    print("Creating sample audits...")
    sample_audits = [
        {
            'name': 'Q4 Retail Banking Audit',
            'audit_code': 'AUD-2024-089',
            'description': 'Comprehensive audit of retail banking operations',
            'audit_type': 'Operational',
            'department': 'Retail Banking',
            'status': 'fieldwork',
            'risk_level': 'high',
            'start_date': datetime(2024, 11, 1).date(),
            'target_completion_date': datetime(2025, 1, 15).date(),
            'assigned_to': users_created[2].id,  # Michael
            'created_by': users_created[1].id  # Ghana (Audit Head)
        },
        {
            'name': 'IT Systems Security Review',
            'audit_code': 'AUD-2024-091',
            'description': 'Security audit of IT systems and infrastructure',
            'audit_type': 'IT',
            'department': 'Information Technology',
            'status': 'planning',
            'risk_level': 'medium',
            'start_date': datetime(2024, 12, 1).date(),
            'target_completion_date': datetime(2025, 2, 1).date(),
            'assigned_to': users_created[3].id,  # Madi
            'created_by': users_created[1].id  # Ghana (Audit Head)
        },
        {
            'name': 'Treasury Operations Audit',
            'audit_code': 'AUD-2024-087',
            'description': 'Audit of treasury operations and controls',
            'audit_type': 'Financial',
            'department': 'Treasury',
            'status': 'reporting',
            'risk_level': 'low',
            'start_date': datetime(2024, 10, 1).date(),
            'target_completion_date': datetime(2024, 12, 31).date(),
            'assigned_to': users_created[2].id,  # Michael
            'created_by': users_created[1].id  # Ghana (Audit Head)
        }
    ]

    for audit_data in sample_audits:
        audit = Audit(**audit_data)
        db.session.add(audit)

    db.session.commit()
    print(f"OK Created {len(sample_audits)} sample audits")


def verify_database():
    """Verify database connection and structure"""
    app = create_app()

    with app.app_context():
        print("🔍 Verifying database connection...")

        try:
            # Test database connection
            db.session.execute(db.text('SELECT 1'))
            print("OK Database connection successful")

            # List all tables
            inspector = db.inspect(db.engine)
            tables = inspector.get_table_names()
            print(f"\n-- Database tables ({len(tables)}):")
            for table in tables:
                columns = inspector.get_columns(table)
                print(f"  • {table} ({len(columns)} columns)")

            # Count records
            user_count = User.query.count()
            audit_count = Audit.query.count()
            report_count = Report.query.count()

            print(f"\n📊 Record counts:")
            print(f"  • Users: {user_count}")
            print(f"  • Audits: {audit_count}")
            print(f"  • Reports: {report_count}")

            print("\nOK Database verification complete!")

        except Exception as e:
            print(f"X Database verification failed: {str(e)}")
            sys.exit(1)


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Initialize AURA Database')
    parser.add_argument('--drop', action='store_true',
                       help='Drop all existing tables (DESTRUCTIVE!)')
    parser.add_argument('--seed', action='store_true',
                       help='Seed database with sample data')
    parser.add_argument('--verify', action='store_true',
                       help='Verify database connection and structure')

    args = parser.parse_args()

    if args.verify:
        verify_database()
    else:
        init_database(drop_existing=args.drop, seed_data=args.seed)
