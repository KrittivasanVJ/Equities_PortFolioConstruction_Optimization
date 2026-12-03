"""portfolio_api — the web service in front of the portfolio engine.

Layers (each module depends only on the ones above it):
    settings       configuration from environment variables
    database       SQLAlchemy engine and sessions
    models         database tables: users, cached prices, analysis runs, audit events
    security       password hashing and signed tokens
    price_store    the Postgres implementation of the engine's PriceStore
    schemas        request and response bodies (JSON uses camelCase)
    analysis       runs the engine and assembles the explainable response
    audit          the audit trail
    dependencies   FastAPI dependencies: database session, current user, roles
    routers/       HTTP endpoints
    main           the application factory
    cli            command-line administration (users, reviewer links)
"""
