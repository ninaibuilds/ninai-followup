# gunicorn reads this file automatically. Starts the reminder loop in each worker after it forks.
def post_fork(server, worker):
    import app
    app.start_scheduler()
