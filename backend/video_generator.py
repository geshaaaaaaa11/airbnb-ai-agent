import os
import json
import requests
import random
import time
from typing import List
from gtts import gTTS
from moviepy import (
    ImageClip,
    AudioFileClip,
    CompositeVideoClip,
    VideoClip,
    concatenate_videoclips
)
from moviepy.video.VideoClip import ColorClip
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import concurrent.futures
import hashlib

# Ensure working directories
os.makedirs("uploads/images", exist_ok=True)
os.makedirs("uploads/videos", exist_ok=True)
os.makedirs("uploads/audio", exist_ok=True)

# Performance Optimization: Font Cache to prevent repeated synchronous disk reads of TTF files
_FONT_CACHE = {}

def get_cached_font(font_path_or_name: str, size: int):
    """
    Caches and returns loaded PIL ImageFonts to avoid repeated file system access.
    """
    key = (font_path_or_name, size)
    if key not in _FONT_CACHE:
        try:
            _FONT_CACHE[key] = ImageFont.truetype(font_path_or_name, size)
        except Exception:
            _FONT_CACHE[key] = None
    return _FONT_CACHE[key]

class VideoGenerator:
    def __init__(self, openai_api_key: str = ""):
        self.openai_api_key = openai_api_key

    def generate_script_and_subtitles(self, title: str, host_name: str, location: str) -> List[dict]:
        """
        Uses OpenAI or a default creative script generation to create custom promo video segments.
        Each segment contains: image_index, text (subtitle), and duration.
        """
        # If OpenAI key is present, we can fetch from OpenAI. Otherwise use a beautiful default.
        if self.openai_api_key:
            try:
                from openai import OpenAI
                client = OpenAI(api_key=self.openai_api_key)
                prompt = (
                    f"Create a 15-second promotional video script for an Airbnb listing titled '{title}' in {location} hosted by {host_name}.\n"
                    f"Break down the script into exactly 4 segments. For each segment, provide a short, catchy, action-oriented text in Russian "
                    f"and specify a duration (3 to 4 seconds). Output strictly as a JSON array of objects with keys 'text' and 'duration'.\n"
                    f"Keep texts friendly, engaging, focusing on booking and luxury."
                )
                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role": "user", "content": prompt}],
                    response_format={"type": "json_object"}
                )
                data = json.loads(response.choices[0].message.content)
                segments = data.get("segments", data.get("script", []))
                if segments:
                    return segments
            except Exception as e:
                print(f"Error calling OpenAI for video script, using default script: {e}")

        # High-quality dynamic Russian script segments
        return [
            {"text": f"Добро пожаловать в потрясающий {title}!", "duration": 4.0},
            {"text": f"Идеальное место для отдыха в {location}.", "duration": 3.5},
            {"text": f"Комфорт, стиль и незабываемые виды.", "duration": 3.5},
            {"text": f"Бронируйте прямо сейчас у {host_name}!", "duration": 4.0}
        ]

    def download_image_by_url(self, url: str) -> str:
        """
        Performance Optimization: Downloads a remote image to a local temp file,
        using an MD5 hash of the URL to prevent downloading duplicate images.
        """
        try:
            url_hash = hashlib.md5(url.encode('utf-8')).hexdigest()
            path = f"uploads/images/temp_{url_hash}.jpg"
            if os.path.exists(path):
                return path
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            res = requests.get(url, headers=headers, timeout=10)
            if res.status_code == 200:
                with open(path, "wb") as f:
                    f.write(res.content)
                return path
        except Exception as e:
            print(f"Error downloading image from {url}: {e}")
        return ""

    def download_image(self, url: str, index: int) -> str:
        """
        Downloads a remote image to a local temp file.
        Backward-compatible wrapper around download_image_by_url.
        """
        return self.download_image_by_url(url)

    def generate_speech(self, text: str, index: int) -> str:
        """
        Generates TTS audio file for the script segment using gTTS.
        """
        try:
            path = f"uploads/audio/speech_{index}_{int(time.time())}.mp3"
            tts = gTTS(text=text, lang='ru')
            tts.save(path)
            return path
        except Exception as e:
            print(f"Error generating Speech: {e}")
            return ""

    def create_text_image(self, text: str, width: int = 1080, height: int = 1920) -> Image.Image:
        """
        Creates a transparent overlay image with beautifully styled Russian subtitles
        suitable for vertical 9:16 mobile videos.
        """
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Load a default font or draw fallback
        font_size = 56

        # Performance Optimization: Use caching for fast font lookup to avoid repeated disk reads
        font = None
        for path in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "Arial"]:
            font = get_cached_font(path, font_size)
            if font is not None:
                break
        if font is None:
            font = ImageFont.load_default()

        # Let's wrap the text nicely
        words = text.split()
        lines = []
        current_line = []
        for word in words:
            if len(" ".join(current_line + [word])) * 20 > width - 100:
                lines.append(" ".join(current_line))
                current_line = [word]
            else:
                current_line.append(word)
        if current_line:
            lines.append(" ".join(current_line))

        full_text = "\n".join(lines)

        # Draw background banner at the bottom third of the vertical screen
        banner_height = len(lines) * 80 + 40
        banner_y = int(height * 0.75)

        # Semi-transparent dark banner background for high readability
        draw.rectangle(
            [(40, banner_y), (width - 40, banner_y + banner_height)],
            fill=(0, 0, 0, 180)
        )

        # Draw Text with beautiful shadow/border
        text_y = banner_y + 20
        for line in lines:
            # Simple text alignment using draw.text
            text_x = int((width - len(line) * 28) / 2) # simplified centering
            if text_x < 60: text_x = 60

            # Draw shadow
            draw.text((text_x + 3, text_y + 3), line, fill=(0, 0, 0, 255), font=font)
            # Draw white main text
            draw.text((text_x, text_y), line, fill=(255, 235, 59, 255), font=font) # Beautiful Gold/Yellow
            text_y += 75

        return img

    def create_video_clip_from_image(self, image_path: str, duration: float, subtitle_text: str, index: int) -> ImageClip:
        """
        Processes listing image, crops to vertical 9:16 aspect ratio, applies panning/zoom simulation,
        adds custom styled Russian subtitles.

        Performance Optimization:
        Pre-composites the subtitle overlay directly onto the background image in-memory using Pillow's fast
        alpha_composite function, avoiding temporary file reads/writes on disk and bypassing computationally
        expensive frame-by-frame alpha blending in MoviePy.
        """
        target_w = 1080
        target_h = 1920

        try:
            # Crop/Resize image to vertical 9:16
            with Image.open(image_path) as img:
                # Calculate coordinates for central crop to 9:16 ratio
                w, h = img.size
                target_ratio = target_w / target_h
                current_ratio = w / h

                if current_ratio > target_ratio:
                    # Too wide, crop sides
                    new_w = int(h * target_ratio)
                    offset = (w - new_w) // 2
                    cropped = img.crop((offset, 0, offset + new_w, h))
                else:
                    # Too tall, crop top/bottom
                    new_h = int(w / target_ratio)
                    offset = (h - new_h) // 2
                    cropped = img.crop((0, offset, w, offset + new_h))

                resized = cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)
                resized_rgba = resized.convert("RGBA")

                # Generate subtitle overlay in-memory
                sub_img = self.create_text_image(subtitle_text, target_w, target_h)

                # Pre-composite the overlay directly on the background image using Pillow's fast C-level alpha composite
                composited_rgba = Image.alpha_composite(resized_rgba, sub_img)

                # Convert to RGB and then directly to a NumPy array for MoviePy's ImageClip
                composited_rgb = composited_rgba.convert("RGB")
                img_array = np.array(composited_rgb)

                # Return the fast-rendering static ImageClip loaded directly from memory
                return ImageClip(img_array).with_duration(duration)
        except Exception as e:
            print(f"Error creating video clip from image: {e}")
            # Fallback color clip
            return ColorClip(size=(target_w, target_h), color=(30, 30, 30), duration=duration)

    def generate_promo_video(self, airbnb_id: str, title: str, host_name: str, location: str, image_urls_str: str) -> str:
        """
        Full video production pipeline. Combines script writing, downloading images,
        TTS vocal generation, subtitle creation, and video synthesis using MoviePy.
        """
        print(f"Starting vertical promo video generation for listing: {title}")

        script = self.generate_script_and_subtitles(title, host_name, location)
        image_urls = [u.strip() for u in image_urls_str.split(",") if u.strip()]

        # Default scenic images if listing has no images
        if not image_urls:
            image_urls = [
                "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?w=800",
                "https://images.unsplash.com/photo-1522771739844-6a9f6d5f14af?w=800",
                "https://images.unsplash.com/photo-1493809842364-78817add7ffb?w=800",
                "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?w=800"
            ]

        # Performance Optimization: Deduplicate required image URLs and download them concurrently
        # using concurrent.futures.ThreadPoolExecutor, reducing I/O latency.
        unique_urls = list(set(image_urls[i % len(image_urls)] for i in range(len(script))))
        url_to_local_path = {}

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(unique_urls), 4)) as executor:
            future_to_url = {executor.submit(self.download_image_by_url, url): url for url in unique_urls}
            for future in concurrent.futures.as_completed(future_to_url):
                url = future_to_url[future]
                try:
                    local_path = future.result()
                    if local_path:
                        url_to_local_path[url] = local_path
                except Exception as exc:
                    print(f"URL {url} generated an exception during download: {exc}")

        clips = []
        speech_clips = []

        try:
            # Process files using the downloaded local paths
            for i, segment in enumerate(script):
                img_url = image_urls[i % len(image_urls)]
                local_img = url_to_local_path.get(img_url, "")
                if not local_img:
                    local_img = self.download_image(img_url, i)
                if not local_img:
                    # Let's create a solid color background image
                    local_img = f"uploads/images/solid_{i}.png"
                    if not os.path.exists(local_img):
                        img = Image.new("RGB", (1080, 1920), color=(18, 18, 18))
                        img.save(local_img)

                segment_duration = segment.get("duration", 3.5)
                sub_text = segment.get("text", "")

                # Create the Video Clip with pre-composited subtitles directly from memory
                clip = self.create_video_clip_from_image(local_img, segment_duration, sub_text, i)

                # Generate Speech TTS
                speech_path = self.generate_speech(sub_text, i)
                if speech_path:
                    try:
                        speech_clip = AudioFileClip(speech_path)
                        # Speed up / fit audio to the segment duration if needed
                        if speech_clip.duration > segment_duration:
                            segment_duration = speech_clip.duration + 0.5
                            clip = clip.with_duration(segment_duration)
                        speech_clips.append(speech_clip.with_start(sum(c.duration for c in clips)))
                    except Exception as audio_err:
                        print(f"Error loading speech audio: {audio_err}")

                clips.append(clip)

            # Concatenate video clips
            final_video_clip = concatenate_videoclips(clips, method="compose")

            # Set speech audio tracks
            if speech_clips:
                from moviepy.audio.AudioClip import CompositeAudioClip
                composite_audio = CompositeAudioClip(speech_clips)
                final_video_clip = final_video_clip.with_audio(composite_audio)

            # Output filepath
            output_filename = f"promo_{airbnb_id}_{int(time.time())}.mp4"
            output_filepath = os.path.join("uploads/videos", output_filename)

            # Write video file using optimized settings for mobile/web
            final_video_clip.write_videofile(
                output_filepath,
                fps=24,
                codec="libx264",
                audio_codec="aac",
                logger=None
            )

            # Close all resources to prevent locking
            final_video_clip.close()
            for c in clips:
                c.close()
            for s in speech_clips:
                s.close()

            print(f"Successfully generated vertical promo video at: {output_filepath}")
            return output_filepath

        except Exception as e:
            print(f"Failed to generate promo video: {e}")
            return ""

if __name__ == "__main__":
    vg = VideoGenerator()
    test_img = "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?w=800"
    path = vg.generate_promo_video("test_id", "Уютный лофт в Майами", "Екатерина", "Майами", test_img)
    print(f"Test compilation path: {path}")
