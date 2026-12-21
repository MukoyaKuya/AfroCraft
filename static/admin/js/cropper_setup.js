/**
 * Ujuzi.Space Professional Image Cropper Setup
 * Integrates Cropper.js with Django Admin File Inputs
 */

(function($) {
    'use strict';

    $(document).ready(function() {
        if (window.Cropper) {
            initializeCropping();
            return;
        }

        console.warn('Ujuzi.Space Cropper: Cropper.js is unavailable; file uploads will proceed without client-side cropping.');
    });

    function initializeCropping() {
        console.log('Ujuzi.Space Cropper: Initializing...');
        // Modal HTML for Cropping
        const modalHtml = `
            <div id="cropper-modal" style="display:none; position:fixed; inset:0; background:rgba(0,0,0,0.85); z-index:999999; flex-direction:column; align-items:center; justify-content:center; padding:20px; font-family:'Plus Jakarta Sans', sans-serif;">
                <div style="background:white; border-radius:24px; padding:32px; max-width:90%; max-height:90%; overflow:hidden; display:flex; flex-direction:column; gap:20px; box-shadow:0 25px 50px -12px rgba(0,0,0,0.5);">
                    <div style="display:flex; justify-content:between; align-items:center; width: 100%;">
                        <h3 style="margin:0; font-size:18px; font-weight:700; color:#0f172a;">Refine Image Selection</h3>
                        <span style="font-size:12px; color:#64748b; font-weight:600; margin-left:auto;">Executive Quality Control</span>
                    </div>
                    <div style="max-width:800px; max-height:500px; overflow:hidden; border-radius:12px; background:#f8fafc; border: 1px solid #e2e8f0;">
                        <img id="cropper-image" src="" style="max-width:100%;">
                    </div>
                    <div style="display:flex; gap:12px; justify-content:end; width:100%;">
                        <button id="cropper-cancel" type="button" style="padding:10px 20px; border-radius:10px; border:1px solid #e2e8f0; background:white; color:#64748b; font-weight:700; cursor:pointer; font-size:12px;">Cancel</button>
                        <button id="cropper-confirm" type="button" style="padding:10px 24px; border-radius:10px; border:none; background:#2563eb; color:white; font-weight:700; cursor:pointer; font-size:12px;">Confirm & Apply Crop</button>
                    </div>
                </div>
            </div>
        `;
        
        if (!$('#cropper-modal').length) {
            $('body').append(modalHtml);
        }

        let currentInput = null;
        let cropper = null;

        // Listen for all image file inputs
        $(document).on('change', 'input[type="file"]', function(e) {
            const file = e.target.files[0];
            if (file && file.type.startsWith('image/')) {
                currentInput = e.target;
                const name = currentInput.name || "";
                
                console.log('Ujuzi.Space Cropper: File change detected on', name);

                // Don't re-trigger if we're programmatically setting the file after crop
                if (currentInput.getAttribute('data-is-cropping')) {
                    currentInput.removeAttribute('data-is-cropping');
                    return;
                }

                const reader = new FileReader();
                reader.onload = function(event) {
                    const configuredRatio = parseFloat(currentInput.dataset.cropAspect);
                    const configuredWidth = parseInt(currentInput.dataset.cropWidth, 10);
                    const configuredHeight = parseInt(currentInput.dataset.cropHeight, 10);
                    const img = document.getElementById('cropper-image');

                    $('#cropper-modal').css('display', 'flex');
                    
                    if (cropper) cropper.destroy();
                    
                    // Determine ratio based on context
                    let ratio = Number.isFinite(configuredRatio) ? configuredRatio : NaN;
                    const path = window.location.pathname;

                    // 1. Profile / Logo Settings (Square)
                    if (!Number.isFinite(configuredRatio) && (name.endsWith('profile_image') || name.endsWith('logo') || $(currentInput).closest('.field-logo').length)) {
                        ratio = 1;
                    } 
                    // 2. Banner Settings (Wide)
                    else if (!Number.isFinite(configuredRatio) && name.endsWith('banner_image')) {
                        ratio = 3;
                    }
                    // 3. Article Cover / Generic Images (16:9 or Flexible)
                    else if (!Number.isFinite(configuredRatio) && (path.includes('/article/') || name.endsWith('image'))) {
                        // For gallery inlines, we keep it flexible (NaN)
                        // For main article image, we use 16:9
                        if (!$(currentInput).closest('.inline-related').length && !$(currentInput).closest('.tabular').length) {
                            ratio = 1.777; // 16:9
                        }
                    }
                    // 4. Advertisement Settings
                    else if (!Number.isFinite(configuredRatio) && name.endsWith('media_file')) {
                        ratio = 1.91; // Standard Ad ratio
                    }

                    console.log('Ujuzi.Space Cropper: Ratio set to', ratio);

                    img.onload = function() {
                        cropper = new Cropper(img, {
                            aspectRatio: ratio,
                            viewMode: 1,
                            autoCropArea: 1,
                            responsive: true,
                        });
                    };
                    img.src = event.target.result;

                    currentInput.dataset.cropOutputWidth = Number.isFinite(configuredWidth) ? configuredWidth : '';
                    currentInput.dataset.cropOutputHeight = Number.isFinite(configuredHeight) ? configuredHeight : '';
                };
                reader.readAsDataURL(file);
            }
        });

        $('#cropper-cancel').on('click', function() {
            $('#cropper-modal').hide();
            if (currentInput) currentInput.value = ''; // Reset if cancelled
        });

        $('#cropper-confirm').on('click', function() {
            if (!cropper) return;

            const outputWidth = parseInt(currentInput.dataset.cropOutputWidth, 10);
            const outputHeight = parseInt(currentInput.dataset.cropOutputHeight, 10);
            const canvasOptions = {
                maxWidth: 1600,
                maxHeight: 1600,
                imageSmoothingQuality: 'high'
            };
            if (Number.isFinite(outputWidth) && Number.isFinite(outputHeight)) {
                canvasOptions.width = outputWidth;
                canvasOptions.height = outputHeight;
            }
            const canvas = cropper.getCroppedCanvas(canvasOptions);

            canvas.toBlob((blob) => {
                const fileName = currentInput.files[0].name.replace(/\.[^/.]+$/, "") + "_cropped.jpg";
                const croppedFile = new File([blob], fileName, { type: 'image/jpeg' });
                
                // Using DataTransfer to programmatically set file input
                const dataTransfer = new DataTransfer();
                dataTransfer.items.add(croppedFile);
                
                currentInput.setAttribute('data-is-cropping', 'true');
                currentInput.files = dataTransfer.files;
                
                // Trigger preview change if any
                $(currentInput).trigger('change');
                
                $('#cropper-modal').hide();
                console.log('Ujuzi.Space Cropper: Executive Crop Applied Successfully');
            }, 'image/jpeg', 0.92);
        });
    }

})(window.django ? window.django.jQuery : window.jQuery);
