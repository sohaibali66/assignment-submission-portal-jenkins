from pathlib import Path

from flask import Flask, render_template, request

from services import validate_submission
from storage import init_db, list_submissions, save_submission


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        {
            "SECRET_KEY": "dev-secret-key",
            "DATABASE_PATH": str(Path(__file__).resolve().parent / "submissions.db"),
        }
    )

    if test_config:
        app.config.update(test_config)

    init_db(app.config["DATABASE_PATH"])

    @app.route("/health")
    def health():
        return {"status": "ok"}

    @app.route("/", methods=["GET", "POST"])
    def index():
        form_data = {
            "student_name": "",
            "registration_number": "",
            "assignment_title": "",
            "submission_url": "",
        }
        success_message = None
        error_message = None

        if request.method == "POST":
            form_data = {
                "student_name": request.form.get("student_name", ""),
                "registration_number": request.form.get("registration_number", ""),
                "assignment_title": request.form.get("assignment_title", ""),
                "submission_url": request.form.get("submission_url", ""),
            }

            validation_errors = validate_submission(form_data)
            if validation_errors:
                error_message = next(iter(validation_errors.values()))
                return render_template(
                    "index.html",
                    form=form_data,
                    submissions=list_submissions(app.config["DATABASE_PATH"]),
                    error_message=error_message,
                    success_message=None,
                )

            save_result = save_submission(
                student_name=form_data["student_name"],
                registration_number=form_data["registration_number"],
                assignment_title=form_data["assignment_title"],
                submission_url=form_data["submission_url"],
                db_path=app.config["DATABASE_PATH"],
            )

            if save_result["success"]:
                success_message = "Submission saved successfully."
                form_data = {
                    "student_name": "",
                    "registration_number": "",
                    "assignment_title": "",
                    "submission_url": "",
                }

        submissions = list_submissions(app.config["DATABASE_PATH"])
        return render_template(
            "index.html",
            form=form_data,
            submissions=submissions,
            error_message=error_message,
            success_message=success_message,
        )

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
