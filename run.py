from app import create_app

app = create_app()

if __name__ == "__main__":
    # not 5000: macOS AirPlay Receiver also listens there
    app.run(debug=True, port=5001)
