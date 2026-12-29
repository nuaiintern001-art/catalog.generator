
document.addEventListener("DOMContentLoaded", function () {
    const modeCards = document.querySelectorAll(".mode-card");
    const referenceImage = document.getElementById("referenceImage");
    const imagePreview = document.getElementById("imagePreview");
    const transformPrompt = document.getElementById("transformPrompt");
    const transformBtn = document.getElementById("transformBtn");
    const uploadStatus = document.getElementById("uploadStatus");

    let selectedMode = "fabric";
    let uploadedFile = null;

    const modeInstructions = {
        fabric: "Describe the garment you want created from this fabric...",
        outfit: "Describe the model, pose and background for this outfit...",
        model: "Describe the new outfit you want the reference model to wear..."
    };

    modeCards.forEach(function (card) {
        card.addEventListener("click", function () {
            modeCards.forEach(item => item.classList.remove("selected"));
            card.classList.add("selected");

            selectedMode = card.dataset.mode;
            transformPrompt.placeholder = modeInstructions[selectedMode];

            uploadStatus.textContent = "Mode selected. Upload your reference image.";
        });
    });

    referenceImage.addEventListener("change", function () {
        const file = referenceImage.files[0];

        if (!file) return;

        if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
            uploadStatus.textContent = "Please select a JPG, PNG or WEBP image.";
            referenceImage.value = "";
            return;
        }

        uploadedFile = file;

        imagePreview.src = URL.createObjectURL(file);
        imagePreview.style.display = "block";

        uploadStatus.textContent = "Image uploaded: " + file.name;
    });

    
transformBtn.addEventListener("click", async function () {
    if (!uploadedFile) {
        uploadStatus.textContent = "Please upload a reference image first.";
        return;
    }

    transformBtn.disabled = true;
    uploadStatus.textContent = "Uploading image and starting transformation...";

    try {
        const formData = new FormData();

        formData.append("image", uploadedFile);
        formData.append("mode", selectedMode);
        formData.append("prompt", transformPrompt.value.trim());

        const response = await fetch("/api/transform", {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Could not start transformation.");
        }

        uploadStatus.textContent = "Generating your image...";

        let completed = false;

        for (let attempt = 0; attempt < 900; attempt++) {
            await new Promise(resolve => setTimeout(resolve, 2000));

            const statusResponse = await fetch(`/api/status/${data.job_id}`);
            const statusData = await statusResponse.json();

            if (statusData.status === "completed") {
                const imageResponse = await fetch(`/api/image/${data.job_id}`);

                if (!imageResponse.ok) {
                    throw new Error("Could not retrieve generated image.");
                }

                const imageBlob = await imageResponse.blob();
                const imageUrl = URL.createObjectURL(imageBlob);

                const result = document.getElementById("transformResult");
                result.innerHTML = "";

                const image = document.createElement("img");
                image.src = imageUrl;
                image.alt = "Transformed fashion catalogue";
                image.style.cssText =
                    "display:block;max-width:100%;max-height:550px;margin:25px auto;border-radius:10px;";

                const download = document.createElement("a");
                download.href = imageUrl;
                download.download = "catalog-transformation.png";
                download.textContent = "Download Image";
                download.style.cssText =
                    "display:block;text-align:center;color:#702b3c;margin:15px;";

                result.append(image, download);

                uploadStatus.textContent = "Transformation completed!";
                completed = true;
                break;
            }

            if (statusData.status === "failed") {
                throw new Error(statusData.error || "Image generation failed.");
            }

            uploadStatus.textContent =
                `Generating your image... (${attempt + 1}/900)`;
        }

        if (!completed) {
            throw new Error("Generation timed out. Please check ComfyUI.");
        }

    } catch (error) {
        uploadStatus.textContent = "Error: " + error.message;
    } finally {
        transformBtn.disabled = false;
    }
});

});
