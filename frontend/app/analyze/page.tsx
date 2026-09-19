"use client";

import { useState, type ChangeEvent } from "react";

import Navbar from "../components/Navbar";
import AnalysisResult from "../components/AnalysisResult";

import type {
  AnalysisResultData,
  PhotoInspection,
} from "../types/analysis";

export default function AnalyzePage() {
  const [selectedImage, setSelectedImage] = useState<string | null>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const [isAnalyzing, setIsAnalyzing] = useState(false);

  const [showAnalysis, setShowAnalysis] = useState(false);

  const [photoInfo, setPhotoInfo] = useState<PhotoInspection | null>(null);

  const [analysisData, setAnalysisData] =
    useState<AnalysisResultData | null>(null);

  // ==========================================================
  // IMAGE SELECT
  // ==========================================================

  const handleImageChange = (
    event: ChangeEvent<HTMLInputElement>,
  ) => {
    const file = event.target.files?.[0];

    if (!file) return;

    const imageUrl = URL.createObjectURL(file);

    setSelectedImage(imageUrl);
    setSelectedFile(file);

    setShowAnalysis(false);
    setAnalysisData(null);
    setPhotoInfo(null);
  };

  // ==========================================================
  // HELPERS
  // ==========================================================

  const clamp = (value: number, min = 0, max = 100) => {
    return Math.max(min, Math.min(max, value));
  };

  const toNumber = (
    value: string | number | null | undefined,
  ): number | null => {
    if (value === null || value === undefined) {
      return null;
    }

    const parsed = Number(value);

    return Number.isFinite(parsed) ? parsed : null;
  };

  // ==========================================================
  // CREATE FRONTEND ANALYSIS FROM FASTAPI RESPONSE
  // ==========================================================

  const buildAnalysisResult = (
    inspection: PhotoInspection,
  ): AnalysisResultData => {
    const brightness = inspection.metrics.brightness;
    const contrast = inspection.metrics.contrast;
    const saturation = inspection.metrics.saturation;
    const sharpness = inspection.metrics.sharpness;

    const shadowClipping =
      inspection.exposure.shadow_clipping;

    const highlightClipping =
      inspection.exposure.highlight_clipping;

    // --------------------------------------------------------
    // EXPOSURE SCORE
    // --------------------------------------------------------

    let exposureScore = 100;

    if (highlightClipping > 10) {
      exposureScore -= 35;
    } else if (highlightClipping > 5) {
      exposureScore -= 20;
    } else if (highlightClipping > 2) {
      exposureScore -= 10;
    }

    if (shadowClipping > 10) {
      exposureScore -= 30;
    } else if (shadowClipping > 5) {
      exposureScore -= 15;
    } else if (shadowClipping > 2) {
      exposureScore -= 8;
    }

    if (brightness < 60 || brightness > 195) {
      exposureScore -= 15;
    }

    exposureScore = Math.round(
      clamp(exposureScore),
    );

    // --------------------------------------------------------
    // FOCUS SCORE
    // --------------------------------------------------------

    /*
      The backend sharpness value is an image measurement.

      We normalize it into a simple 0–100 UI score.
      This is not an AI judgement; it is only a presentation
      of the measured sharpness.
    */

    const focusScore = Math.round(
      clamp(sharpness * 5),
    );

    // --------------------------------------------------------
    // LIGHTING SCORE
    // --------------------------------------------------------

    let lightingScore = 70;

    if (brightness >= 80 && brightness <= 180) {
      lightingScore += 15;
    }

    if (highlightClipping < 5) {
      lightingScore += 8;
    }

    if (shadowClipping < 5) {
      lightingScore += 7;
    }

    lightingScore = Math.round(
      clamp(lightingScore),
    );

    // --------------------------------------------------------
    // COMPOSITION SCORE
    // --------------------------------------------------------

    /*
      We currently don't have a true computer-vision
      composition model in the FastAPI response.

      Therefore this score is deliberately conservative.
      It should not pretend that SHASHIN has detected
      rule-of-thirds, subject placement, leading lines, etc.
    */

    let compositionScore = 65;

    const aspectRatio =
      inspection.image.aspect_ratio;

    if (
      aspectRatio >= 0.6 &&
      aspectRatio <= 2.0
    ) {
      compositionScore += 5;
    }

    if (contrast >= 20 && contrast <= 80) {
      compositionScore += 5;
    }

    compositionScore = Math.round(
      clamp(compositionScore),
    );

    // --------------------------------------------------------
    // OVERALL SCORE
    // --------------------------------------------------------

    const overallScore = Math.round(
      exposureScore * 0.30 +
        focusScore * 0.25 +
        lightingScore * 0.20 +
        compositionScore * 0.25,
    );

    // --------------------------------------------------------
    // STRENGTHS
    // --------------------------------------------------------

    const strengths: string[] = [];

    if (highlightClipping < 5) {
      strengths.push(
        "Highlight clipping is relatively limited.",
      );
    }

    if (shadowClipping < 5) {
      strengths.push(
        "Shadow clipping is relatively limited.",
      );
    }

    if (
      brightness >= 80 &&
      brightness <= 180
    ) {
      strengths.push(
        "Average brightness is within a moderate range.",
      );
    }

    if (contrast >= 40) {
      strengths.push(
        "The image has a noticeable level of tonal contrast.",
      );
    }

    if (saturation >= 100) {
      strengths.push(
        "The image contains relatively strong color saturation.",
      );
    }

    if (strengths.length === 0) {
      strengths.push(
        "The photograph contains measurable tonal and color information that can be evaluated further.",
      );
    }

    // --------------------------------------------------------
    // IMPROVEMENTS
    // --------------------------------------------------------

    const improvements: string[] = [];

    if (sharpness < 15) {
      improvements.push(
        "The image has relatively limited edge detail and may appear soft.",
      );
    }

    if (highlightClipping >= 5) {
      improvements.push(
        "Some highlight detail may be at risk of being lost.",
      );
    }

    if (shadowClipping >= 5) {
      improvements.push(
        "Some shadow detail may be approaching the darkest tonal range.",
      );
    }

    if (contrast < 20) {
      improvements.push(
        "The image has relatively low tonal contrast.",
      );
    }

    if (improvements.length === 0) {
      improvements.push(
        "Continue experimenting with composition, light, and camera settings to develop your photographic control.",
      );
    }

    // --------------------------------------------------------
    // WHY IT MATTERS
    // --------------------------------------------------------

    let whyTitle =
      "Understand your exposure";

    let whyExplanation =
      "Exposure affects how much detail is preserved in the darkest and brightest parts of a photograph.";

    if (sharpness < 15) {
      whyTitle = "Understand image sharpness";

      whyExplanation =
        "Sharpness affects how clearly fine details and edges are recorded in your photograph.";
    } else if (highlightClipping >= 5) {
      whyTitle = "Protect highlight detail";

      whyExplanation =
        "Very bright areas can lose texture when they become clipped, so controlling exposure can help preserve important highlight detail.";
    } else if (contrast < 20) {
      whyTitle = "Understand tonal contrast";

      whyExplanation =
        "Contrast describes the difference between darker and brighter areas and can strongly influence the visual separation within a photograph.";
    }

    // --------------------------------------------------------
    // PRACTICE CHALLENGE
    // --------------------------------------------------------

    let practiceTitle =
      "Shoot the same subject three ways.";

    let practiceDescription =
      "Take three photographs while changing your position, composition, or exposure. Compare the resulting images.";

    if (sharpness < 15) {
      practiceTitle =
        "Practice getting sharper photographs.";

      practiceDescription =
        "Photograph the same subject three times. Keep the composition similar while experimenting with shutter speed, focus placement, and camera stability.";
    } else if (highlightClipping >= 5) {
      practiceTitle =
        "Practice protecting highlights.";

      practiceDescription =
        "Photograph the same subject at three different exposures. Compare the brightest areas and look for the point where highlight detail begins to disappear.";
    } else if (contrast < 20) {
      practiceTitle =
        "Practice creating stronger tonal separation.";

      practiceDescription =
        "Photograph the same subject in three lighting situations and compare how the relationship between shadows and highlights changes.";
    }

    // --------------------------------------------------------
    // RETURN
    // --------------------------------------------------------

    return {
      overallScore,

      scores: [
        {
          name: "Composition",
          score: compositionScore,
        },
        {
          name: "Exposure",
          score: exposureScore,
        },
        {
          name: "Lighting",
          score: lightingScore,
        },
        {
          name: "Focus",
          score: focusScore,
        },
      ],

      strengths,

      improvements,

      whyItMatters: {
        title: whyTitle,
        explanation: whyExplanation,
      },

      practiceChallenge: {
        title: practiceTitle,
        description: practiceDescription,
      },
    };
  };

  // ==========================================================
  // ANALYZE PHOTO
  // ==========================================================

  const handleAnalyze = async () => {
    if (!selectedFile) return;

    setIsAnalyzing(true);
    setShowAnalysis(false);

    try {
      const formData = new FormData();

      formData.append("file", selectedFile);

      const response = await fetch(
        "http://localhost:8000/api/v1/photos/upload",
        {
          method: "POST",
          body: formData,
        },
      );

      if (!response.ok) {
        throw new Error(
          `Photo upload failed: ${response.status}`,
        );
      }

      const uploadResult =
        (await response.json()) as PhotoInspection;

      console.log(
        "SHASHIN FastAPI response:",
        uploadResult,
      );

      // ------------------------------------------------------
      // SAVE COMPLETE PHOTO INSPECTION
      // ------------------------------------------------------

      setPhotoInfo(uploadResult);

      // ------------------------------------------------------
      // BUILD ANALYSIS FROM ACTUAL FASTAPI RESPONSE
      // ------------------------------------------------------

      const frontendAnalysis =
        buildAnalysisResult(uploadResult);

      console.log(
        "SHASHIN generated analysis:",
        frontendAnalysis,
      );

      setAnalysisData(frontendAnalysis);

      setShowAnalysis(true);
    } catch (error) {
      console.error(
        "SHASHIN analysis error:",
        error,
      );

      alert(
        error instanceof Error
          ? error.message
          : "SHASHIN could not analyze this photo.",
      );
    } finally {
      setIsAnalyzing(false);
    }
  };

  // ==========================================================
  // CHOOSE ANOTHER PHOTO
  // ==========================================================

  const handleChooseAnother = () => {
    if (selectedImage) {
      URL.revokeObjectURL(selectedImage);
    }

    setSelectedImage(null);
    setSelectedFile(null);

    setShowAnalysis(false);
    setIsAnalyzing(false);

    setAnalysisData(null);
    setPhotoInfo(null);
  };

  // ==========================================================
  // RENDER
  // ==========================================================

  return (
    <main className="min-h-screen bg-zinc-50 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-50">
      <Navbar />

      <section className="px-6 py-12 md:px-10 lg:px-16">
        <div className="mx-auto max-w-7xl">

          {/* ==================================================
              HEADER
          ================================================== */}

          {!showAnalysis && (
            <div className="mb-10">
              <p className="mb-3 text-sm font-medium uppercase tracking-[0.2em] text-zinc-500">
                Photo Analysis
              </p>

              <h1 className="text-4xl font-semibold tracking-tight md:text-6xl">
                Understand your shot.
              </h1>

              <p className="mt-4 max-w-2xl text-lg leading-8 text-zinc-500 dark:text-zinc-400">
                Upload a photograph and SHASHIN will help
                you understand what works, what could be
                improved, and what to practice next.
              </p>
            </div>
          )}

          {/* ==================================================
              UPLOAD AREA
          ================================================== */}

          {!selectedImage && !showAnalysis && (
            <div className="rounded-[32px] border border-dashed border-zinc-300 bg-white p-8 dark:border-zinc-700 dark:bg-zinc-900 md:p-16">

              <label
                htmlFor="photo-upload"
                className="flex min-h-[420px] cursor-pointer flex-col items-center justify-center rounded-3xl bg-zinc-50 text-center transition hover:bg-zinc-100 dark:bg-zinc-950 dark:hover:bg-zinc-900"
              >
                <div className="mb-6 flex h-20 w-20 items-center justify-center rounded-full bg-zinc-900 text-3xl text-white dark:bg-white dark:text-zinc-900">
                  +
                </div>

                <h2 className="text-2xl font-semibold">
                  Drop your photo here
                </h2>

                <p className="mt-3 max-w-md text-zinc-500 dark:text-zinc-400">
                  Or click to browse your computer.
                  JPG, PNG, WEBP and RAW photographs
                  are supported.
                </p>

                <span className="mt-8 rounded-full bg-zinc-900 px-6 py-3 text-sm font-medium text-white dark:bg-white dark:text-zinc-900">
                  Choose Photo
                </span>

                <input
                  id="photo-upload"
                  type="file"
                  accept="image/*,.nef,.cr2,.cr3,.arw,.dng,.tif,.tiff"
                  onChange={handleImageChange}
                  className="hidden"
                />
              </label>
            </div>
          )}

          {/* ==================================================
              IMAGE PREVIEW
          ================================================== */}

          {selectedImage && !showAnalysis && (
            <div className="grid gap-8 lg:grid-cols-[1.4fr_0.6fr]">

              {/* IMAGE */}

              <div className="overflow-hidden rounded-[32px] bg-zinc-900 p-4">
                <img
                  src={selectedImage}
                  alt="Selected photograph"
                  className="max-h-[650px] w-full rounded-2xl object-contain"
                />
              </div>

              {/* CONTROLS */}

              <div className="flex flex-col justify-between rounded-[32px] border border-zinc-200 bg-white p-8 dark:border-zinc-800 dark:bg-zinc-900">

                <div>
                  <p className="text-sm font-medium uppercase tracking-[0.15em] text-zinc-500">
                    Ready for analysis
                  </p>

                  <h2 className="mt-4 text-3xl font-semibold">
                    Let us understand this photo.
                  </h2>

                  <p className="mt-4 leading-7 text-zinc-500 dark:text-zinc-400">
                    SHASHIN will analyze the photograph
                    using the image itself and the camera
                    information available in its metadata.
                  </p>

                  {/* FILE INFORMATION */}

                  {selectedFile && (
                    <div className="mt-8 rounded-2xl bg-zinc-50 p-5 dark:bg-zinc-950">

                      <p className="text-sm font-medium">
                        Selected photo
                      </p>

                      <p className="mt-2 break-all text-sm text-zinc-500 dark:text-zinc-400">
                        {selectedFile.name}
                      </p>

                      <p className="mt-1 text-xs text-zinc-400">
                        {(selectedFile.size / 1024 / 1024).toFixed(
                          2,
                        )}{" "}
                        MB
                      </p>

                    </div>
                  )}

                </div>

                {/* BUTTONS */}

                <div className="mt-8 space-y-3">

                  <button
                    onClick={handleAnalyze}
                    disabled={isAnalyzing}
                    className="w-full rounded-full bg-zinc-950 px-6 py-4 text-sm font-medium text-white transition hover:bg-zinc-800 disabled:cursor-not-allowed disabled:opacity-60 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200"
                  >
                    {isAnalyzing
                      ? "Analyzing your photo..."
                      : "Analyze Photo"}
                  </button>

                  <button
                    onClick={handleChooseAnother}
                    disabled={isAnalyzing}
                    className="w-full rounded-full border border-zinc-200 px-6 py-4 text-sm font-medium transition hover:bg-zinc-100 disabled:cursor-not-allowed disabled:opacity-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
                  >
                    Choose Another Photo
                  </button>

                </div>

              </div>
            </div>
          )}

          {/* ==================================================
              ANALYSIS RESULT
          ================================================== */}

          {showAnalysis &&
            analysisData &&
            photoInfo && (
              <div className="space-y-10">

                {/* PHOTO SUMMARY */}

                <div className="rounded-[32px] border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">

                  <div className="flex flex-col gap-6 md:flex-row md:items-center md:justify-between">

                    <div>
                      <p className="text-sm font-medium uppercase tracking-[0.15em] text-zinc-500">
                        Analyzed Photograph
                      </p>

                      <h1 className="mt-2 break-all text-2xl font-semibold">
                        {photoInfo.filename}
                      </h1>
                    </div>

                    <div className="text-left md:text-right">

                      <p className="text-sm text-zinc-500">
                        Camera
                      </p>

                      <p className="mt-1 font-medium">
                        {photoInfo.exif.Model ??
                          "Camera information unavailable"}
                      </p>

                    </div>

                  </div>

                  {/* CAMERA SETTINGS */}

                  <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">

                    <div className="rounded-2xl bg-zinc-50 p-4 dark:bg-zinc-950">
                      <p className="text-xs uppercase tracking-wider text-zinc-500">
                        ISO
                      </p>

                      <p className="mt-1 font-semibold">
                        {photoInfo.exif.ISO ?? "—"}
                      </p>
                    </div>

                    <div className="rounded-2xl bg-zinc-50 p-4 dark:bg-zinc-950">
                      <p className="text-xs uppercase tracking-wider text-zinc-500">
                        Aperture
                      </p>

                      <p className="mt-1 font-semibold">
                        {photoInfo.exif.Aperture ?? "—"}
                      </p>
                    </div>

                    <div className="rounded-2xl bg-zinc-50 p-4 dark:bg-zinc-950">
                      <p className="text-xs uppercase tracking-wider text-zinc-500">
                        Shutter
                      </p>

                      <p className="mt-1 font-semibold">
                        {photoInfo.exif.ShutterSpeed ?? "—"}
                      </p>
                    </div>

                    <div className="rounded-2xl bg-zinc-50 p-4 dark:bg-zinc-950">
                      <p className="text-xs uppercase tracking-wider text-zinc-500">
                        Focal Length
                      </p>

                      <p className="mt-1 font-semibold">
                        {photoInfo.exif.FocalLength ?? "—"}
                      </p>
                    </div>

                  </div>
                </div>

                {/* MAIN ANALYSIS */}

                <AnalysisResult
                  data={analysisData}
                  onAnalyzeAnother={handleChooseAnother}
                />

              </div>
            )}

        </div>
      </section>
    </main>
  );
}