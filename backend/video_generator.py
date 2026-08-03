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

# Ensure working directories
os.makedirs("uploads/images", exist_ok=True)
os.makedirs("uploads/videos", exist_ok=True)
os.makedirs("uploads/audio", exist_ok=True)

# Cache loaded font to avoid expensive disk/system font loading repeatedly.
_FONT_CACHE = {}

def get_cached_font(font_size: int = 56) -> ImageFont.ImageFont:
    if font_size not in _FONT_CACHE:
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size)
        except Exception:
            try:
                font = ImageFont.truetype("Arial", font_size)
            except Exception:
                font = ImageFont.load_default()
        _FONT_CACHE[font_size] = font
    return _FONT_CACHE[font_size]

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

    def download_image(self, url: str, index: int) -> str:
        """
        Downloads a remote image to a local temp file.
        """
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            res = requests.get(url, headers=headers, timeout=10)
            if res.status_code == 200:
                path = f"uploads/images/temp_{index}_{int(time.time())}.jpg"
                with open(path, "wb") as f:
                    f.write(res.content)
                return path
        except Exception as e:
            print(f"Error downloading image from {url}: {e}")
        return ""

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

    def pre_composite_subtitles(self, base_image: Image.Image, text: str) -> Image.Image:
        """
        Pre-composites beautifully styled Russian subtitles directly onto the base listing image in-memory.
        This completely eliminates:
          1. Generating/saving a separate transparent subtitle overlay image to disk.
          2. The costly alpha-blending and file operations associated with overlaying in MoviePy.
        """
        width, height = base_image.size

        # Ensure base image is RGBA for blending drawing layers
        if base_image.mode != "RGBA":
            img = base_image.convert("RGBA")
        else:
            img = base_image.copy()

        # Create transparent draw layer
        draw_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(draw_layer)

        font_size = 56
        font = get_cached_font(font_size)

        # Wrap text nicely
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
            text_x = int((width - len(line) * 28) / 2) # simplified centering
            if text_x < 60:
                text_x = 60

            # Draw shadow
            draw.text((text_x + 3, text_y + 3), line, fill=(0, 0, 0, 255), font=font)
            # Draw white main text in Gold/Yellow
            draw.text((text_x, text_y), line, fill=(255, 235, 59, 255), font=font)
            text_y += 75

        # Alpha composite the drawing layer directly onto the base listing image in-memory
        composited = Image.alpha_composite(img, draw_layer)
        return composited

    def create_video_clip_from_image(self, image_path: str, duration: float, subtitle_text: str, index: int) -> ImageClip:
        """
        Processes listing image, crops to vertical 9:16 aspect ratio, pre-composites subtitles in-memory,
        and directly creates an ImageClip using an in-memory NumPy RGB array.
        This optimizes rendering speed by avoiding multiple redundant file writes/reads.
        """
        target_w = 1080
        target_h = 1920

        try:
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

                # Pre-composite the subtitles onto the cropped and resized image in-memory
                final_img_rgba = self.pre_composite_subtitles(resized, subtitle_text)

                # Convert RGBA to RGB numpy array for MoviePy (avoids writing intermediate images to disk!)
                final_img_rgb = final_img_rgba.convert("RGB")
                img_array = np.array(final_img_rgb)

                # Directly initialize ImageClip using the NumPy array!
                base_clip = ImageClip(img_array).with_duration(duration)
                return base_clip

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

        # Deduplicate and clean URLs to avoid downloading the same image multiple times
        seen = set()
        image_urls = []
        for u in image_urls_str.split(","):
            u_stripped = u.strip()
            if u_stripped and u_stripped not in seen:
                seen.add(u_stripped)
                image_urls.append(u_stripped)

        # Default scenic images if listing has no images
        if not image_urls:
            image_urls = [
                "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?w=800",
                "https://images.unsplash.com/photo-1522771739844-6a9f6d5f14af?w=800",
                "https://images.unsplash.com/photo-1493809842364-78817add7ffb?w=800",
                "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?w=800"
            ]

        clips = []
        speech_clips = []

        try:
            # ⚡ OPTIMIZATION: Concurrently download all unique images
            from concurrent.futures import ThreadPoolExecutor
            max_workers = max(1, len(image_urls))
            downloaded_images = [None] * len(image_urls)

            def download_task(url, index):
                try:
                    return self.download_image(url, index)
                except Exception as e:
                    print(f"Concurrency error downloading image: {e}")
                    return ""

            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {executor.submit(download_task, url, idx): idx for idx, url in enumerate(image_urls)}
                for future in futures:
                    idx = futures[future]
                    downloaded_images[idx] = future.result()

            # Clean up/download files
            for i, segment in enumerate(script):
                # Retrieve from pre-downloaded list (or fallback)
                img_idx = i % len(downloaded_images)
                local_img = downloaded_images[img_idx] if img_idx < len(downloaded_images) else None

                if not local_img:
                    # Let's create a solid color background image
                    local_img = f"uploads/images/solid_{i}.png"
                    img = Image.new("RGB", (1080, 1920), color=(18, 18, 18))
                    img.save(local_img)

                segment_duration = segment.get("duration", 3.5)
                sub_text = segment.get("text", "")

                # Create the Video Clip with subtitles (all optimized, in-memory)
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
