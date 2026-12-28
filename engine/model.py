"""AdaIN networks: a frozen VGG-19 encoder and a trainable decoder.

The layer order must not change, because the saved weight files are keyed by
layer position.
"""
import torch
from torch import nn


def _conv(in_ch, out_ch, relu=True):
    """Reflection-padded 3x3 convolution, returned as a list of layers."""
    layers = [nn.ReflectionPad2d(1), nn.Conv2d(in_ch, out_ch, 3)]
    if relu:
        layers.append(nn.ReLU())
    return layers


def _pool():
    return nn.MaxPool2d(2, 2, ceil_mode=True)


class Encoder(nn.Module):
    """VGG-19 up to relu4_1, split so training can read four feature levels."""

    def __init__(self, weights_path):
        super().__init__()
        layers = [
            nn.Conv2d(3, 3, 1),
            *_conv(3, 64),                                      # relu1_1
            *_conv(64, 64), _pool(),
            *_conv(64, 128),                                    # relu2_1
            *_conv(128, 128), _pool(),
            *_conv(128, 256),                                   # relu3_1
            *_conv(256, 256), *_conv(256, 256), *_conv(256, 256), _pool(),
            *_conv(256, 512),                                   # relu4_1
        ]
        vgg = nn.Sequential(*layers)

        # The checkpoint holds the full VGG-19; keep only the layers used here.
        # This file uses PyTorch's old format, which the safe loader rejects.
        # Full unpickling can run code, so only load a file you trust.
        state = torch.load(weights_path, map_location="cpu", weights_only=False)
        vgg.load_state_dict({key: state[key] for key in vgg.state_dict()})

        self.stages = nn.ModuleList(
            [vgg[0:4], vgg[4:11], vgg[11:18], vgg[18:31]]
        )
        self.requires_grad_(False)

    def forward(self, x):
        features = []
        for stage in self.stages:
            x = stage(x)
            features.append(x)
        return features


class Decoder(nn.Module):
    """Turns relu4_1 features back into an image."""

    def __init__(self):
        super().__init__()

        def up():
            return nn.Upsample(scale_factor=2, mode="nearest")

        self.net = nn.Sequential(
            *_conv(512, 256), up(),
            *_conv(256, 256), *_conv(256, 256), *_conv(256, 256),
            *_conv(256, 128), up(),
            *_conv(128, 128),
            *_conv(128, 64), up(),
            *_conv(64, 64),
            *_conv(64, 3, relu=False),
        )

    def forward(self, x):
        return self.net(x)


def mean_std(features, eps=1e-5):
    """Per-channel mean and standard deviation of an NCHW tensor."""
    flat = features.flatten(2)
    mean = flat.mean(dim=2)[:, :, None, None]
    std = (flat.var(dim=2, unbiased=False) + eps).sqrt()[:, :, None, None]
    return mean, std


def adain(content, style):
    """Give the content features the colour and texture statistics of the style."""
    c_mean, c_std = mean_std(content)
    s_mean, s_std = mean_std(style)
    return (content - c_mean) / c_std * s_std + s_mean
