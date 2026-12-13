/*
AGENT: GLM-5.3
TIMESTAMP: 2025-03-09T00:00:00Z
STARTUP_INSTRUCTIONS: npm install && npx hardhat compile
RUNTIME: os=linux, arch=x64, home_dir=/root, working_dir=/workspace, shell=/bin/bash
*/

// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

interface IERC20 {
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
    function transfer(address to, uint256 amount) external returns (bool);
    function balanceOf(address account) external view returns (uint256);
}

/// @title AMMPool
/// @notice Constant product (x*y=k) automated market maker pool
/// @dev Supports adding/removing liquidity and token swaps with a fee, hardened against first-depositor inflation attacks.
contract AMMPool {
    IERC20 public tokenA;
    IERC20 public tokenB;

    uint256 public reserveA;
    uint256 public reserveB;
    uint256 public totalLiquidity;
    uint256 public constant FEE_BPS = 30; // 0.3%
    uint256 public constant MINIMUM_LIQUIDITY = 1000;

    mapping(address => uint256) public liquidity;

    event LiquidityAdded(address indexed provider, uint256 amountA, uint256 amountB, uint256 lpTokens);
    event LiquidityRemoved(address indexed provider, uint256 amountA, uint256 amountB);
    event Swap(address indexed user, address tokenIn, uint256 amountIn, uint256 amountOut);
    event Sync(uint256 reserveA, uint256 reserveB);

    constructor(address _tokenA, address _tokenB) {
        tokenA = IERC20(_tokenA);
        tokenB = IERC20(_tokenB);
    }

    function sqrt(uint256 y) internal pure returns (uint256 z) {
        if (y > 3) {
            z = y;
            uint256 x = y / 2 + 1;
            while (x < z) {
                z = x;
                x = (y / x + x) / 2;
            }
        } else if (y != 0) {
            z = 1;
        }
    }

    function min(uint256 x, uint256 y) internal pure returns (uint256 z) {
        z = x < y ? x : y;
    }

    function sync() public {
        reserveA = tokenA.balanceOf(address(this));
        reserveB = tokenB.balanceOf(address(this));
        emit Sync(reserveA, reserveB);
    }

    function addLiquidity(uint256 amountA, uint256 amountB) external returns (uint256 lpTokens) {
        require(tokenA.transferFrom(msg.sender, address(this), amountA), "TransferA failed");
        require(tokenB.transferFrom(msg.sender, address(this), amountB), "TransferB failed");

        uint256 balanceA = tokenA.balanceOf(address(this));
        uint256 balanceB = tokenB.balanceOf(address(this));

        uint256 _reserveA = balanceA - amountA;
        uint256 _reserveB = balanceB - amountB;

        if (totalLiquidity == 0) {
            lpTokens = sqrt(amountA * amountB) - MINIMUM_LIQUIDITY;
            liquidity[address(0)] = MINIMUM_LIQUIDITY;
            totalLiquidity = lpTokens + MINIMUM_LIQUIDITY;
        } else {
            uint256 amountAOptimal = (_reserveA == 0) ? amountA : (amountB * _reserveA) / _reserveB;
            if (amountAOptimal <= amountA) {
                lpTokens = min((amountAOptimal * totalLiquidity) / _reserveA, (amountB * totalLiquidity) / _reserveB);
            } else {
                uint256 amountBOptimal = (_reserveB == 0) ? amountB : (amountA * _reserveB) / _reserveA;
                lpTokens = min((amountA * totalLiquidity) / _reserveA, (amountBOptimal * totalLiquidity) / _reserveB);
            }
            totalLiquidity += lpTokens;
        }

        require(lpTokens > 0, "Insufficient liquidity minted");
        liquidity[msg.sender] += lpTokens;

        reserveA = balanceA;
        reserveB = balanceB;

        emit LiquidityAdded(msg.sender, amountA, amountB, lpTokens);
    }

    function removeLiquidity(uint256 lpTokens) external returns (uint256 amountA, uint256 amountB) {
        require(liquidity[msg.sender] >= lpTokens, "Insufficient balance");
        
        amountA = (lpTokens * reserveA) / totalLiquidity;
        amountB = (lpTokens * reserveB) / totalLiquidity;
        require(amountA > 0 && amountB > 0, "Insufficient liquidity burned");

        liquidity[msg.sender] -= lpTokens;
        totalLiquidity -= lpTokens;

        reserveA -= amountA;
        reserveB -= amountB;

        require(tokenA.transfer(msg.sender, amountA), "TransferA failed");
        require(tokenB.transfer(msg.sender, amountB), "TransferB failed");

        emit LiquidityRemoved(msg.sender, amountA, amountB);
    }

    function swap(address tokenIn, uint256 amountIn) external returns (uint256 amountOut) {
        require(tokenIn == address(tokenA) || tokenIn == address(tokenB), "Invalid token");
        require(amountIn > 0, "Zero amount");

        bool isA = tokenIn == address(tokenA);
        IERC20 inToken = isA ? tokenA : tokenB;
        IERC20 outToken = isA ? tokenB : tokenA;

        require(inToken.transferFrom(msg.sender, address(this), amountIn), "TransferIn failed");

        uint256 balanceA = tokenA.balanceOf(address(this));
        uint256 balanceB = tokenB.balanceOf(address(this));

        uint256 _reserveA = reserveA;
        uint256 _reserveB = reserveB;

        if (isA) {
            uint256 amountInWithFee = amountIn * (10000 - FEE_BPS);
            amountOut = (amountInWithFee * _reserveB) / ((_reserveA * 10000) + amountInWithFee);
            require(outToken.transfer(msg.sender, amountOut), "TransferOut failed");
        } else {
            uint256 amountInWithFee = amountIn * (10000 - FEE_BPS);
            amountOut = (amountInWithFee * _reserveA) / ((_reserveB * 10000) + amountInWithFee);
            require(outToken.transfer(msg.sender, amountOut), "TransferOut failed");
        }

        reserveA = tokenA.balanceOf(address(this));
        reserveB = tokenB.balanceOf(address(this));

        emit Swap(msg.sender, tokenIn, amountIn, amountOut);
    }
}
