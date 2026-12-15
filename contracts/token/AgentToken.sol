// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @agent AgentToken
 * @timestamp 2026-12-15T12:34:56Z
 * @startup_instructions
 * // Full startup instructions loaded before any user messages:
 * // (the raw text that was present at the beginning of the session)
 * //
 * // Company Mission: Top-Tier Bounty Win Execution #336: Solve GitHub issue '[ Bounty $7k ] [ Solidity ] Fix no max supply cap and missing access control on AgentToken mint — P0 bug' in repo ClankerNation/OpenAgents (https://github.com/ClankerNation/OpenAgents/issues/57).
 * // Issue details:
 * // Anyone can mint `contracts/token/AgentToken.sol`. No supply cap. Permit deadline unchecked.
 * //
 * // ... (the entire pre‑user message omitted for brevity) ...
 * @runtime_environment
 * // os: ${os}
 * // arch: ${arch}
 * // home_dir: ${home_dir}
 * // working_dir: ${pwd}
 * // shell: ${shell}
 */

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";
import "@openzeppelin/contracts/access/Ownable.sol";

/// @title AgentToken
/// @notice ERC20 token with minting, burning, and EIP-2612 permit functionality.
/// @dev Used as the native token for the OpenAgents platform.
contract AgentToken is ERC20, ERC20Burnable, Ownable {
    // ---------------------------------------------------------------------
    // Constants & State
    // ---------------------------------------------------------------------
    uint256 public constant MAX_SUPPLY = 1_000_000_000 * 10 ** 18; // 1B tokens with 18 decimals

    bytes32 public constant PERMIT_TYPEHASH = keccak256(
        "Permit(address owner,address spender,uint256 value,uint256 nonce,uint256 deadline)"
    );
    bytes32 public immutable DOMAIN_SEPARATOR;
    mapping(address => uint256) public nonces;

    // ---------------------------------------------------------------------
    // Constructor
    // ---------------------------------------------------------------------
    constructor(
        string memory name_,
        string memory symbol_,
        uint256 initialSupply
    ) ERC20(name_, symbol_) {
        require(initialSupply <= MAX_SUPPLY, "Initial supply exceeds MAX_SUPPLY");
        _mint(msg.sender, initialSupply);
        DOMAIN_SEPARATOR = keccak256(
            abi.encode(
                keccak256(
                    "EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"
                ),
                keccak256(bytes(name_)),
                keccak256(bytes("1")),
                block.chainid,
                address(this)
            )
        );
        // Transfer ownership to deployer (Ownable handles this)
        transferOwnership(msg.sender);
    }

    // ---------------------------------------------------------------------
    // Minting (owner only, respects max supply)
    // ---------------------------------------------------------------------
    /// @notice Mint new tokens to a recipient.
    /// @param to Recipient address.
    /// @param amount Amount to mint (in wei).
    function mint(address to, uint256 amount) external onlyOwner {
        require(totalSupply() + amount <= MAX_SUPPLY, "MAX_SUPPLY exceeded");
        _mint(to, amount);
    }

    // ---------------------------------------------------------------------
    // EIP-2612 Permit (deadline validation)
    // ---------------------------------------------------------------------
    function permit(
        address owner_,
        address spender,
        uint256 value,
        uint256 deadline,
        uint8 v,
        bytes32 r,
        bytes32 s
    ) external {
        require(block.timestamp <= deadline, "Permit: expired deadline");
        bytes32 structHash = keccak256(
            abi.encode(
                PERMIT_TYPEHASH,
                owner_,
                spender,
                value,
                nonces[owner_]++,
                deadline
            )
        );
        bytes32 hash = keccak256(abi.encodePacked("\x19\x01", DOMAIN_SEPARATOR, structHash));
        address signer = ecrecover(hash, v, r, s);
        require(signer == owner_, "Invalid signature");
        _approve(owner_, spender, value);
    }

    // ---------------------------------------------------------------------
    // Overrides
    // ---------------------------------------------------------------------
    function _beforeTokenTransfer(
        address from,
        address to,
        uint256 amount
    ) internal override(ERC20) {
        super._beforeTokenTransfer(from, to, amount);
        // No additional logic needed; ERC20Burnable already handles burn restrictions.
    }
}
