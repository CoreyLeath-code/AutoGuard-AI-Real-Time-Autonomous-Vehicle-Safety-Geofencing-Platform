"""Configurable experimental vision transformer for offline research."""

import torch
import torch.nn as nn


class PatchEmbedding(nn.Module):
    def __init__(self, img_size=224, patch_size=16, emb_dim=256):
        super().__init__()
        if img_size <= 0 or patch_size <= 0 or img_size % patch_size:
            raise ValueError("Image size must be divisible by positive patch size")
        if emb_dim <= 0:
            raise ValueError("Embedding size must be positive")
        self.img_size = img_size
        self.num_patches = (img_size // patch_size) ** 2
        self.proj = nn.Conv2d(3, emb_dim, kernel_size=patch_size, stride=patch_size)

    def forward(self, x):
        if x.ndim != 4 or x.shape[1:] != (3, self.img_size, self.img_size):
            raise ValueError("Expected batch of configured RGB images")
        return self.proj(x).flatten(2).transpose(1, 2)


class TransformerPerception(nn.Module):
    def __init__(
        self,
        emb_dim=256,
        num_heads=8,
        num_layers=4,
        num_classes=5,
        img_size=224,
        patch_size=16,
        dropout=0.1,
    ):
        super().__init__()
        if emb_dim <= 0 or num_heads <= 0 or emb_dim % num_heads:
            raise ValueError("Embedding size must be divisible by positive head count")
        if num_layers <= 0 or num_classes <= 0:
            raise ValueError("Layer and class counts must be positive")
        self.patch_embed = PatchEmbedding(img_size, patch_size, emb_dim)
        self.position = nn.Parameter(
            torch.zeros(1, self.patch_embed.num_patches, emb_dim)
        )
        nn.init.normal_(self.position, std=0.02)
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=emb_dim,
            nhead=num_heads,
            dim_feedforward=4 * emb_dim,
            dropout=dropout,
            batch_first=True,
        )
        self.transformer = nn.TransformerEncoder(
            encoder_layer, num_layers=num_layers, enable_nested_tensor=False
        )
        self.cls_head = nn.Linear(emb_dim, num_classes)

    def forward(self, x):
        tokens = self.patch_embed(x) + self.position
        encoded = self.transformer(tokens)
        return self.cls_head(encoded.mean(dim=1))
