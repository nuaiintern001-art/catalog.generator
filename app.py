
from flask import Flask, jsonify, request, send_file, send_from_directory, session, redirect, url_for
import os
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import requests
import json
import time
import random
import threading
from pathlib import Path
from io import BytesIO
import uuid
from flask_cors import CORS

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "local-development-secret-change-later"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
CORS(app, resources={
    r"/api/*": {"origins": ["http://127.0.0.1:5000", "http://localhost:5000"]}
})

BASE_DIR = Path(__file__).parent
FRONTEND_DIR = BASE_DIR / "frontend"
USERS_DIR = BASE_DIR / "users"
USERS_FILE = USERS_DIR / "users.json"

USERS_DIR.mkdir(exist_ok=True)

if not USERS_FILE.exists():
    USERS_FILE.write_text("{}", encoding="utf-8")
COMFYUI_URL = "http://127.0.0.1:8188"
OLLAMA_URL = "http://127.0.0.1:11434"
OLLAMA_MODEL = "qwen2.5:3b"

WORKFLOW_PATH = (
    BASE_DIR / "workflow" / "Textile_Catalog_Upscale_API.json"
)
TRANSFORM_WORKFLOW_PATH = (
    BASE_DIR / "workflow" / "Textile_Catalog_Transform_API.json"
)

generation_lock = threading.Lock()
jobs = {}
jobs_lock = threading.Lock()


# USER SIGNUP
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "GET":
        return send_from_directory(FRONTEND_DIR, "signup.html")

    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")

    if not username or not password:
        return jsonify({"error": "Enter username and password."}), 400

    if len(password) < 8:
        return jsonify({"error": "Password must contain at least 8 characters."}), 400

    try:
        with open(USERS_FILE, "r", encoding="utf-8") as file:
            users = json.load(file)

        if username in users:
            return jsonify({"error": "Username already exists."}), 409

        users[username] = generate_password_hash(password)

        with open(USERS_FILE, "w", encoding="utf-8") as file:
            json.dump(users, file, indent=4)

        return jsonify({"success": True, "message": "Signup successful."})

    except (OSError, json.JSONDecodeError) as error:
        return jsonify({"error": str(error)}), 500


# USER LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return send_from_directory(FRONTEND_DIR, "login.html")

    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")

    try:
        with open(USERS_FILE, "r", encoding="utf-8") as file:
            users = json.load(file)

        stored_password = users.get(username)

        if not stored_password or not check_password_hash(stored_password, password):
            return jsonify({"error": "Invalid username or password."}), 401

        session.clear()
        session["username"] = username

        return jsonify({"success": True, "message": "Login successful."})

    except (OSError, json.JSONDecodeError) as error:
        return jsonify({"error": str(error)}), 500


# USER LOGOUT
@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"success": True, "message": "Logged out."})


# LOGIN REQUIRED DECORATOR
def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "username" not in session:
            return jsonify({"error": "Please log in first."}), 401
        return function(*args, **kwargs)

    return wrapper


# WEBSITE FILES
@app.route("/")
def home():
    if "username" not in session:
        return redirect(url_for("login"))

    return send_from_directory(FRONTEND_DIR, "index.html")



@app.route("/style.css")
def style():
    return send_from_directory(FRONTEND_DIR, "style.css")


@app.route("/script.js")
def script():
    return send_from_directory(FRONTEND_DIR, "script.js")

@app.route("/upload.html")
@login_required
def upload_page():
    return send_from_directory(FRONTEND_DIR, "upload.html")


@app.route("/upload.js")
@login_required
def upload_script():
    return send_from_directory(FRONTEND_DIR, "upload.js")
# LLM PROMPT GENERATION
@app.route("/api/generate-prompt", methods=["POST"])
@login_required
def generate_prompt():
    data = request.get_json(silent=True) or {}

    product_info = data.get("product_info", "").strip()

    if not product_info:
        return jsonify({
            "error": "Please provide product information."
        }), 400

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "stream": False,
                "messages": [
                    {
                        "role": "system",
                        

"content": (
    "You are an expert commercial fashion catalogue "
    "photography prompt engineer.\n\n"

    "Convert the user's product information into one "
    "professional, detailed image-generation prompt.\n\n"

    "PRODUCT ACCURACY:\n"
    "Preserve every specified garment detail exactly, "
    "including garment type, colour, fabric, fit, neckline, "
    "sleeves, length, patterns, embroidery and construction. "
    "Never invent, remove or change product features. "
    "Respect restrictions such as no prints or no embroidery.\n\n"

    "MODEL:\n"
    "Select the correct gender and age group based on the "
    "product information. Respect the specified age. "
    "Never use an adult model for children's clothing.\n\n"

    "PHOTOGRAPHY:\n"
    "Use professional commercial catalogue photography. "
    "By default, show a front-facing full-body view with "
    "a simple natural standing pose, soft balanced lighting "
    "and a clean complementary background. "
    "Follow any photography preferences specified by the user. "
    "Keep the garment fully visible and in sharp focus.\n\n"

    "REALISM:\n"
    "Describe realistic fabric texture, folds and draping. "
    "Do not add unrequested jewellery, bags, hats, footwear "
    "or other accessories. Do not invent poses or gestures.\n\n"

    "OUTPUT:\n"
    "Return one cohesive, detailed prompt in natural English. "
    "Avoid repetition. Do not include headings, explanations "
    "or multiple alternatives. Preserve all product details."
)

                    },
                    {
                        "role": "user",
                        "content": product_info
                    }
                ]
            },
            timeout=(10, 180)
        )

        response.raise_for_status()

        result = response.json()
        generated_prompt = result["message"]["content"].strip()

        if not generated_prompt:
            raise ValueError("Ollama returned an empty prompt.")

        return jsonify({
            "success": True,
            "generated_prompt": generated_prompt
        })

    except requests.RequestException as error:
        return jsonify({
            "error": "Could not connect to Ollama.",
            "details": str(error)
        }), 503

    except (KeyError, ValueError) as error:
        return jsonify({
            "error": "Could not generate a valid prompt.",
            "details": str(error)
        }), 500

# HEALTH CHECK
@app.route("/api/health", methods=["GET"])
@login_required
def health():
    try:
        response = requests.get(
            f"{COMFYUI_URL}/system_stats",
            timeout=5
        )
        response.raise_for_status()

        return jsonify({
            "status": "ok",
            "comfyui": "connected"
        })

    except requests.RequestException as error:
        return jsonify({
            "status": "error",
            "comfyui": "not connected",
            "message": str(error)
        }), 503


# BACKGROUND IMAGE GENERATION
def generate_image(job_id, user_prompt):
    try:
        print("Starting image generation...")
        print("User prompt:", user_prompt)

        with open(WORKFLOW_PATH, "r", encoding="utf-8") as file:
            workflow = json.load(file)

       
        quality_prompt = (
    "Photorealistic premium fashion catalogue photography, "
    "faithfully reproduce the exact garment described in the prompt, "
    "strict colour accuracy, accurate garment construction, "
    "preserve all specified sleeves, neckline, buttons, pockets, "
    "prints and patterns, "
    "realistic fabric texture and natural fabric draping, "
    "realistic human anatomy and proportions, "
    "professional studio photography, "
    "sharp focus, balanced exposure, "
    "full-body composition, clear visibility of the entire garment. "
)
        workflow["74"]["inputs"]["text"] = (
    user_prompt + ", " + quality_prompt
)
        print("PROMPT SENT TO COMFYUI:")
        print(workflow["74"]["inputs"]["text"])

        workflow["75"]["inputs"]["seed"] = random.randint(
            1, 2**32 - 1
        )

        response = requests.post(
            f"{COMFYUI_URL}/prompt",
            json={"prompt": workflow},
            timeout=30
        )
        response.raise_for_status()

        prompt_id = response.json().get("prompt_id")

        if not prompt_id:
            raise RuntimeError(
                "ComfyUI did not return a prompt ID."
            )

        print("ComfyUI prompt ID:", prompt_id)

        deadline = time.time() + 1800
        image_info = None

        while time.time() < deadline:
            history_response = requests.get(
                f"{COMFYUI_URL}/history/{prompt_id}",
                timeout=15
            )
            history_response.raise_for_status()

            history = history_response.json().get(prompt_id, {})
            outputs = history.get("outputs", {})

            images = outputs.get("78", {}).get("images", [])

            if not images:
                for node_output in outputs.values():
                    if isinstance(node_output, dict):
                        found_images = node_output.get("images", [])
                        if found_images:
                            images = found_images
                            break

            if images:
                image_info = images[0]
                print("Generated image:", image_info)
                break

            time.sleep(3)

        if image_info is None:
            raise TimeoutError(
                "Image generation timed out. Check the ComfyUI queue."
            )

        image_response = requests.get(
            f"{COMFYUI_URL}/view",
            params={
                "filename": image_info["filename"],
                "subfolder": image_info.get("subfolder", ""),
                "type": image_info.get("type", "output")
            },
            timeout=120
        )
        image_response.raise_for_status()

        if not image_response.content:
            raise RuntimeError(
                "ComfyUI returned an empty image."
            )

        print("Image successfully retrieved.")

        with jobs_lock:
            jobs[job_id]["image"] = image_response.content
            jobs[job_id]["status"] = "completed"

        print("Job completed:", job_id)

        with jobs_lock:
            jobs[job_id]["image"] = image_response.content
            jobs[job_id]["status"] = "completed"

        print("Job completed:", job_id)

    except Exception as error:
        print("Generation error:", error)

        with jobs_lock:
            jobs[job_id]["status"] = "failed"
            jobs[job_id]["error"] = str(error)

    finally:
        generation_lock.release()
# IMAGE TRANSFORMATION
def generate_transform_image(job_id, user_prompt, mode, image_name):
    try:
        print("Starting image transformation...")
        print("Mode:", mode)

        with open(TRANSFORM_WORKFLOW_PATH, "r", encoding="utf-8") as file:
            workflow = json.load(file)

        mode_instructions = {
            "fabric": (
                "Use the uploaded fabric as a visual reference. "
                "Create a fashion garment using its visible colours, "
                "patterns and texture, displayed on a fashion model. "
            ),
            "outfit": (
                "Use the uploaded clothing as a visual reference. "
                "Create a fashion catalogue photograph showing the outfit "
                "worn by a model. "
            ),
            "model": (
                "Use the uploaded model photograph as a visual reference. "
                "Create a fashion catalogue image with the requested styling. "
            )
        }

        quality_prompt = (
    "Professional photorealistic fashion catalogue photography, "
    "high-quality fabric texture, accurate clothing details, "
    "natural human proportions, realistic lighting, "
    "clear clothing visibility, full-body fashion photograph. "
)

        workflow["82"]["inputs"]["image"] = image_name
        workflow["74"]["inputs"]["text"] = (
            quality_prompt
            + mode_instructions[mode]
            + user_prompt
        )
        workflow["75"]["inputs"]["seed"] = random.randint(1, 2**32 - 1)

        response = requests.post(
            f"{COMFYUI_URL}/prompt",
            json={"prompt": workflow},
            timeout=30
        )
        response.raise_for_status()

        prompt_id = response.json().get("prompt_id")

        if not prompt_id:
            raise RuntimeError("ComfyUI did not return a prompt ID.")

        deadline = time.time() + 1800
        image_info = None

        while time.time() < deadline:
            history_response = requests.get(
                f"{COMFYUI_URL}/history/{prompt_id}",
                timeout=15
            )
            history_response.raise_for_status()

            history = history_response.json().get(prompt_id, {})
            outputs = history.get("outputs", {})
            images = outputs.get("78", {}).get("images", [])

            if not images:
                for node_output in outputs.values():
                    if isinstance(node_output, dict):
                        images = node_output.get("images", [])
                        if images:
                            break

            if images:
                image_info = images[0]
                break

            time.sleep(3)

        if image_info is None:
            raise TimeoutError("Image transformation timed out.")

        image_response = requests.get(
            f"{COMFYUI_URL}/view",
            params={
                "filename": image_info["filename"],
                "subfolder": image_info.get("subfolder", ""),
                "type": image_info.get("type", "output")
            },
            timeout=120
        )
        image_response.raise_for_status()

        with jobs_lock:
            jobs[job_id]["image"] = image_response.content
            jobs[job_id]["status"] = "completed"

        print("Transformation completed:", job_id)

    except Exception as error:
        print("Transformation error:", error)

        with jobs_lock:
            jobs[job_id]["status"] = "failed"
            jobs[job_id]["error"] = str(error)

    finally:
        generation_lock.release()

@app.route("/api/transform", methods=["POST"])
@login_required
def transform():
    uploaded_file = request.files.get("image")
    mode = request.form.get("mode", "fabric")
    user_prompt = request.form.get("prompt", "").strip()

    if not uploaded_file:
        return jsonify({"error": "Please upload an image."}), 400

    if mode not in ("fabric", "outfit", "model"):
        return jsonify({"error": "Invalid transformation mode."}), 400

    if uploaded_file.mimetype not in (
        "image/jpeg", "image/png", "image/webp"
    ):
        return jsonify({"error": "Use a JPG, PNG or WEBP image."}), 400

    if not generation_lock.acquire(blocking=False):
        return jsonify({
            "error": "Another image is being generated. Please wait."
        }), 429

    try:
        upload_response = requests.post(
            f"{COMFYUI_URL}/upload/image",
            files={
                "image": (
                    uploaded_file.filename,
                    uploaded_file.stream,
                    uploaded_file.mimetype
                )
            },
            data={"overwrite": "true"},
            timeout=120
        )
        upload_response.raise_for_status()

        image_name = upload_response.json().get("name")

        if not image_name:
            raise RuntimeError("ComfyUI did not return an uploaded image name.")

        job_id = str(uuid.uuid4())

        with jobs_lock:
            jobs[job_id] = {
                "status": "processing",
                "image": None,
                "error": None
            }

        worker = threading.Thread(
            target=generate_transform_image,
            args=(job_id, user_prompt, mode, image_name),
            daemon=True
        )
        worker.start()

        return jsonify({
            "job_id": job_id,
            "status": "processing"
        }), 202

    except Exception as error:
        generation_lock.release()
        return jsonify({"error": str(error)}), 500


# START GENERATION
@app.route("/api/generate", methods=["POST"])
@login_required
def generate():
    print("GENERATE ROUTE CALLED")
    data = request.get_json(silent=True) or {}
    user_prompt = data.get("prompt", "").strip()

    if not user_prompt:
        return jsonify({
            "error": "Please enter a prompt."
        }), 400

    print("Generation lock currently locked:", generation_lock.locked())
    if not generation_lock.acquire(blocking=False):
        return jsonify({
            "error": "Another image is being generated. Please wait."
        }), 429

    job_id = str(uuid.uuid4())

    with jobs_lock:
        jobs[job_id] = {
            "status": "processing",
            "image": None,
            "error": None
        }

    try:
        worker = threading.Thread(
            target=generate_image,
            args=(job_id, user_prompt),
            daemon=True
        )
        worker.start()

    except Exception as error:
        generation_lock.release()

        with jobs_lock:
            jobs[job_id]["status"] = "failed"
            jobs[job_id]["error"] = str(error)

        return jsonify({
            "error": "Could not start image generation."
        }), 500

    return jsonify({
        "job_id": job_id,
        "status": "processing"
    }), 202

 
# CHECK GENERATION STATUS
@app.route("/api/status/<job_id>", methods=["GET"])
@login_required
def generation_status(job_id):
    with jobs_lock:
        job = jobs.get(job_id)

        if job is None:
            return jsonify({
                "error": "Generation job not found."
            }), 404

        return jsonify({
            "status": job["status"],
            "error": job["error"]
        })


# SEND COMPLETED IMAGE TO WEBSITE
@app.route("/api/image/<job_id>", methods=["GET"])
@login_required
def get_generated_image(job_id):
    with jobs_lock:
        job = jobs.get(job_id)

        if job is None:
            return jsonify({
                "error": "Generation job not found."
            }), 404

        if job["status"] != "completed" or not job["image"]:
            return jsonify({
                "error": "Image is not ready yet."
            }), 404

        image_data = job["image"]

    return send_file(
        BytesIO(image_data),
        mimetype="image/png",
        download_name="textile_catalog.png"
    )


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False,
        threaded=True
    )
