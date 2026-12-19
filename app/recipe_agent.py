"""Step 2: a Strands Agent turns the transcript into a structured recipe.

Strands Agents is AWS's open-source agent framework (counts as "Built on AWS").
We point it at Groq's OpenAI-compatible endpoint so it is free to run.
"""
from pydantic import BaseModel

# TODO(you): design the schema. This is the heart of the project.
# Think about the hard part: what must every ingredient carry so a beginner
# can trust it? Suggested fields to consider:
#   raw_phrase        exactly what the cook said ("ghee andaaz se")
#   estimate / unit   your best guess ("2", "tbsp") or empty if unknowable
#   confidence        how sure: high / medium / low
#   needs_confirmation  should the user ask the cook?
# And for each step: the instruction, the sensory cue ("until it smells nutty"),
# and the timestamp where she said it.


class Ingredient(BaseModel):
    ...


class Step(BaseModel):
    ...


class Recipe(BaseModel):
    ...


def build_agent():
    # TODO(you): create a Strands Agent with an OpenAIModel that uses
    # base_url "https://api.groq.com/openai/v1" and your GROQ_API_KEY.
    # Read: https://strandsagents.com/docs/learning/switching-model-providers/
    raise NotImplementedError


def transcript_to_recipe(transcript_text: str) -> Recipe:
    # TODO(you): write the system prompt. Rules to encode:
    #   never invent a quantity the cook did not imply
    #   keep the original phrase for every vague amount
    #   list "Questions to ask the cook" for anything unclear
    raise NotImplementedError
