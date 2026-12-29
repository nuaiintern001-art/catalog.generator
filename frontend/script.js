
document.addEventListener("DOMContentLoaded", function () {

    // ELEMENTS
    const productName = document.getElementById("productName");
    const productCategory = document.getElementById("productCategory");
    const productColor = document.getElementById("productColor");
    const productMaterial = document.getElementById("productMaterial");
    const productDescription = document.getElementById("productDescription");
    const targetAudience = document.getElementById("targetAudience");
    const stylePreference = document.getElementById("stylePreference");

    const generatePromptBtn = document.getElementById("generatePromptBtn");
    const generatedPromptSection = document.getElementById("generatedPromptSection");
    const generatedPrompt = document.getElementById("generatedPrompt");

    const sendBtn = document.getElementById("sendBtn");
    const chatMessages = document.getElementById("chatMessages");
    const themeToggle = document.getElementById("themeToggle");
    const newChatBtn = document.getElementById("newChatBtn");
    const welcomeSection = document.getElementById("welcomeSection");

    const categoryButtons = document.querySelectorAll(".category-btn");
    const suggestionButtons = document.querySelectorAll(".suggestion-btn");

    const PROMPT_API = "http://127.0.0.1:5000/api/generate-prompt";
const IMAGE_API = "http://127.0.0.1:5000/api/generate";

    let isGenerating = false;
    let isGeneratingPrompt = false;
    let conversation = [];

    // THEME
    const savedTheme = localStorage.getItem("catalogueTheme");

    if (savedTheme === "dark") {
        document.body.classList.add("dark-mode");
    }

    themeToggle.textContent =
        document.body.classList.contains("dark-mode") ? "☀" : "☾";

    themeToggle.type = "button";

    themeToggle.addEventListener("click", function () {
        document.body.classList.toggle("dark-mode");

        const isDark = document.body.classList.contains("dark-mode");

        themeToggle.textContent = isDark ? "☀" : "☾";

        localStorage.setItem(
            "catalogueTheme",
            isDark ? "dark" : "light"
        );
    });

    // CATEGORY BUTTONS
    categoryButtons.forEach(function (button) {
        button.type = "button";

        button.addEventListener("click", function () {
            productCategory.value = button.dataset.category;

            productName.focus();
            document.getElementById("studio").scrollIntoView({
                behavior: "smooth"
            });
        });
    });

    // QUICK SUGGESTIONS
    suggestionButtons.forEach(function (button) {
        button.type = "button";

        button.addEventListener("click", function () {
            productDescription.value = button.textContent.trim();

            document.getElementById("studio").scrollIntoView({
                behavior: "smooth"
            });

            productDescription.focus();
        });
    });

    // DISPLAY TEXT MESSAGE
    function addMessage(message, type) {
        const element = document.createElement("div");

        element.classList.add(
            "message",
            type === "user" ? "user-message" : "bot-message"
        );

        element.textContent = message;

        chatMessages.appendChild(element);
        chatMessages.scrollTop = chatMessages.scrollHeight;

        return element;
    }

    // DISPLAY GENERATED IMAGE
    function addImageMessage(imageUrl) {
        
        const element = document.createElement("div");
        element.classList.add("message", "bot-message");

        const heading = document.createElement("p");
        heading.textContent = "Your generated textile catalogue:";

        const image = document.createElement("img");

        image.src = imageUrl;
        image.alt = "Generated textile catalogue";

        image.style.display = "block";
        image.style.width = "100%";
        image.style.maxWidth = "500px";
        image.style.height = "auto";
        image.style.marginTop = "12px";
        image.style.borderRadius = "12px";

        const download = document.createElement("a");
download.href = imageUrl;
download.download = "textile-catalogue.png";
download.textContent = "⬇ Download Image";
download.className = "download-btn";

element.appendChild(heading);
element.appendChild(image);
element.appendChild(download);

        chatMessages.appendChild(element);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    // WAIT BETWEEN STATUS CHECKS
    function wait(milliseconds) {
        return new Promise(function (resolve) {
            setTimeout(resolve, milliseconds);
        });
    }

    // GENERATE PROMPT USING OLLAMA
    async function generatePrompt() {

        if (isGenerating || isGeneratingPrompt) return;

        const productInfo = {
            name: productName.value.trim(),
            category: productCategory.value.trim(),
            colour: productColor.value.trim(),
            material: productMaterial.value.trim(),
            description: productDescription.value.trim(),
            target_audience: targetAudience.value.trim(),
            photography_style: stylePreference.value.trim()
        };

        const productInfoText = Object.entries(productInfo)
            .filter(function ([key, value]) {
                return value !== "";
            })
            .map(function ([key, value]) {
                return key.replaceAll("_", " ") + ": " + value;
            })
            .join("\n");

        if (!productInfoText) {
            alert("Please enter your product information.");
            productName.focus();
            return;
        }

        isGeneratingPrompt = true;
        generatePromptBtn.disabled = true;
        generatePromptBtn.textContent = "Generating Prompt...";

        generatedPromptSection.hidden = true;

        try {

            const response = await fetch(PROMPT_API, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    product_info: productInfoText
                })
            });
            const responseText = await response.text();
console.log("Prompt API response:", responseText);

const data = JSON.parse(responseText);
            

            if (!response.ok) {
                throw new Error(
                    data.error || "Could not generate the prompt."
                );
            }

            if (!data.generated_prompt) {
                throw new Error("Ollama returned an empty prompt.");
            }

            generatedPrompt.value = data.generated_prompt;

            generatedPromptSection.hidden = false;

            generatedPromptSection.scrollIntoView({
                behavior: "smooth",
                block: "center"
            });

            generatedPrompt.focus();

            console.log("Prompt generated successfully.");

        } catch (error) {

            console.error("Prompt generation error:", error);

            alert("Prompt generation failed: " + error.message);

        } finally {

            isGeneratingPrompt = false;
            generatePromptBtn.disabled = false;
            generatePromptBtn.textContent = "✦ Generate Prompt";
        }
    }

    // IMAGE GENERATION
    async function sendMessage() {

        if (isGenerating || isGeneratingPrompt) return;

        const message = generatedPrompt.value.trim();

        if (!message) {
            alert("Please generate a prompt first.");
            return;
        }

        isGenerating = true;

        sendBtn.disabled = true;
        newChatBtn.disabled = true;
        generatePromptBtn.disabled = true;

        // Keep the homepage and AI Studio visible.
// The generated prompt is already displayed in its textarea.

conversation.push({
    role: "user",
    content: message
});


        const loadingMessage = addMessage(
            "Your image is being generated. Please wait...",
            "bot"
        );

        try {

            // STEP 1: START IMAGE GENERATION
            const startResponse = await fetch(IMAGE_API, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    prompt: message
                })
            });

            const startData = await startResponse.json();

            if (!startResponse.ok) {
                throw new Error(
                    startData.error || "Could not start image generation."
                );
            }

            const jobId = startData.job_id;

            if (!jobId) {
                throw new Error("Backend did not return a job ID.");
            }

            console.log("Generation started:", jobId);

            // STEP 2: CHECK GENERATION STATUS
            let completed = false;
            let attempts = 0;
            const maximumAttempts = 900;

            while (!completed && attempts < maximumAttempts) {

                await wait(2000);
                attempts++;

                const statusResponse = await fetch(
                    "/api/status/" + encodeURIComponent(jobId),
                    { cache: "no-store" }
                );

                if (!statusResponse.ok) {
                    throw new Error("Could not check generation status.");
                }

                const statusData = await statusResponse.json();

                if (statusData.status === "failed") {
                    throw new Error(
                        statusData.error || "Image generation failed."
                    );
                }

                if (statusData.status === "completed") {
                    completed = true;
                    break;
                }

                loadingMessage.textContent =
                    "Generating your textile catalogue... Please wait. " +
                    "This may take several minutes on your CPU.";
            }

            if (!completed) {
                throw new Error(
                    "Generation is taking too long. Please check the backend."
                );
            }

            // STEP 3: FETCH GENERATED IMAGE
            const imageResponse = await fetch(
                "/api/image/" + encodeURIComponent(jobId),
                { cache: "no-store" }
            );

            if (!imageResponse.ok) {
                throw new Error("Could not retrieve the generated image.");
            }

            const imageBlob = await imageResponse.blob();

            if (
                !imageBlob.type.startsWith("image/") ||
                imageBlob.size === 0
            ) {
                throw new Error("Backend did not return a valid image.");
            }

            console.log(
                "Image received:",
                imageBlob.size,
                imageBlob.type
            );

            const imageUrl = URL.createObjectURL(imageBlob);

            loadingMessage.remove();

            addImageMessage(imageUrl);
            conversation.push({
                role: "assistant",
                content: "Generated textile catalogue image."
            });

        } catch (error) {

            console.error("Generation error:", error);

            loadingMessage.textContent =
                "Image generation failed: " + error.message;

        } finally {

            isGenerating = false;

            sendBtn.disabled = false;
            newChatBtn.disabled = false;
            generatePromptBtn.disabled = false;

            generatedPrompt.focus();
        }
    }

    // GENERATE PROMPT BUTTON
    generatePromptBtn.type = "button";

    generatePromptBtn.addEventListener("click", function () {
        generatePrompt();
    });

    // GENERATE IMAGE BUTTON
    sendBtn.type = "button";

    sendBtn.addEventListener("click", function (event) {
        event.preventDefault();
        sendMessage();
    });

    // NEW CREATION
    newChatBtn.type = "button";

    newChatBtn.addEventListener("click", function (event) {

        event.preventDefault();

        if (isGenerating || isGeneratingPrompt) return;

        conversation = [];

        chatMessages.innerHTML = "";

        productName.value = "";
        productCategory.value = "";
        productColor.value = "";
        productMaterial.value = "";
        productDescription.value = "";
        targetAudience.value = "";
        stylePreference.value = "";

        generatedPrompt.value = "";
        generatedPromptSection.hidden = true;

        welcomeSection.style.display = "block";

        document.getElementById("studio").scrollIntoView({
            behavior: "smooth"
        });
    });

    // PREVENT FORM RELOAD
    document.addEventListener("submit", function (event) {
        event.preventDefault();
    }, true);

    console.log("Catalog Generator connected to Flask and Ollama!");

});

document.getElementById("logoutBtn")?.addEventListener("click", async function () {
    try {
        const response = await fetch("/logout", {
            method: "POST"
        });

        if (response.ok) {
            window.location.href = "/login";
        }
    } catch (error) {
        console.error("Logout failed:", error);
    }
});